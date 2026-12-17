"""Chat backend: forwards the conversation to the Foundry agent and streams the reply."""
import os
import time
from collections import defaultdict, deque

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

AGENT = os.environ.get("AGENT_NAME", "how-can-i-help")
project = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
openai = project.get_openai_client()

app = FastAPI()


class Msg(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=4000)


class Chat(BaseModel):
    messages: list[Msg] = Field(min_length=1, max_length=40)


# shortcut: in-memory per-IP limit, resets on restart and is per instance; use API Management or Front Door if this ever scales out.
_hits: dict[str, deque] = defaultdict(deque)


def _rate_limit(ip: str, limit=30, window=600):
    q, now = _hits[ip], time.time()
    while q and q[0] < now - window:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "Too many messages, please try again in a few minutes.")
    q.append(now)


@app.post("/api/chat")
def chat(body: Chat, request: Request):
    ip = (request.headers.get("x-forwarded-for") or request.client.host).split(",")[0].split(":")[0]
    _rate_limit(ip)
    if body.messages[-1].role != "user":
        raise HTTPException(400, "Last message must be from the user.")
    stream = openai.responses.create(
        input=[m.model_dump() for m in body.messages],
        stream=True,
        extra_body={"agent_reference": {"name": AGENT, "type": "agent_reference"}},
    )

    def gen():
        for ev in stream:
            if ev.type == "response.output_text.delta":
                yield ev.delta

    return StreamingResponse(gen(), media_type="text/plain; charset=utf-8")


if os.environ.get("TRAINER"):
    # Local-only "answer as Francesco" mode: never set TRAINER on the public site.
    import json
    from pathlib import Path

    from personas import MAX_TURNS, PERSONAS, persona_turn

    DATA = Path("data/francesco")
    MODEL = os.environ.get("MODEL_DEPLOYMENT", "gpt-5.6-luna")

    class Turn(BaseModel):
        persona_id: str
        messages: list[Msg] = Field(max_length=40)

    class Session(BaseModel):
        persona_id: str
        session_id: str = Field(pattern=r"^[0-9A-Za-z-]{1,40}$")
        turns: list[dict]
        outcome: str | None = Field(default=None, pattern="^(deal|no_deal)$")
        closing: str = Field(default="", max_length=4000)

    @app.get("/api/train/personas")
    def train_personas():
        return {"max_turns": MAX_TURNS, "personas": [{k: p[k] for k in ("id", "name", "business", "place")} for p in PERSONAS.values()]}

    @app.post("/api/train/persona")
    def train_persona(body: Turn):
        if body.persona_id not in PERSONAS:
            raise HTTPException(404, "Unknown persona")
        text, outcome = persona_turn(openai, MODEL, PERSONAS[body.persona_id], [m.model_dump() for m in body.messages], language="English")
        return {"text": text, "outcome": outcome}

    @app.post("/api/train/save")
    def train_save(body: Session):
        if body.persona_id not in PERSONAS:
            raise HTTPException(404, "Unknown persona")
        DATA.mkdir(parents=True, exist_ok=True)
        path = DATA / f"{body.persona_id}-{body.session_id}.json"
        path.write_text(json.dumps(body.model_dump(), ensure_ascii=False, indent=1), "utf-8")
        return {"saved": str(path)}


app.mount("/", StaticFiles(directory="static", html=True), name="static")
