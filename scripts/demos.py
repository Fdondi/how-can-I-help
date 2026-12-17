"""Play each persona against the live Foundry agent and save transcripts to static/demos.json.

uv run scripts/demos.py [persona_id ...]   (needs FOUNDRY_PROJECT_ENDPOINT, MODEL_DEPLOYMENT; az login)
"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from personas import MAX_TURNS, PERSONAS, persona_turn  # noqa: E402

AGENT = {"agent_reference": {"name": os.environ.get("AGENT_NAME", "how-can-i-help"), "type": "agent_reference"}}
client = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential()).get_openai_client(max_retries=8)


def play(p: dict) -> dict | None:
    try:
        return _play(p)
    except Exception as e:  # one filtered/failed persona must not lose the others
        print(f"{p['id']}: FAILED {str(e)[:150]}", flush=True)


def _play(p: dict) -> dict:
    msgs: list[dict] = []
    for _ in range(MAX_TURNS):
        turn, outcome = persona_turn(client, os.environ["MODEL_DEPLOYMENT"], p, msgs)
        if turn:
            msgs.append({"role": "user", "content": turn})
        if outcome:
            break
        msgs.append({"role": "assistant", "content": client.responses.create(input=msgs, extra_body=AGENT).output_text.strip()})
    print(f"{p['id']}: {len(msgs)} messages, {outcome or 'no outcome (hit cap)'}", flush=True)
    return {k: p[k] for k in ("id", "name", "business", "place", "language")} | {"outcome": outcome, "messages": msgs}


personas = list(PERSONAS.values())
only = set(sys.argv[1:])
out = ROOT / "static/demos.json"
existing = {d["id"]: d for d in json.loads(out.read_text("utf-8"))} if out.exists() else {}
todo = [p for p in personas if not only or p["id"] in only]
with ThreadPoolExecutor(2) as ex:
    existing |= {d["id"]: d for d in ex.map(play, todo) if d}
ordered = [existing[p["id"]] for p in personas if p["id"] in existing]
out.write_text(json.dumps(ordered, ensure_ascii=False, indent=1), "utf-8")
