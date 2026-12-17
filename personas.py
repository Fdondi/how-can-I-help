"""Persona simulator shared by scripts/demos.py and the local 'answer as Francesco' mode."""
import json
from pathlib import Path

GREETING = "Hi! What kind of business do you run, and what takes up more of your time than it should?"  # same as static/index.html
MAX_TURNS = 12  # safety cap only: conversations normally end with [DEAL] or [NO DEAL]
PERSONAS = {p["id"]: p for p in json.loads((Path(__file__).parent / "scripts/personas.json").read_text("utf-8"))}
OUTCOMES = {"[NO DEAL]": "no_deal", "[DEAL]": "deal"}

SIMULATOR = """You are role-playing a visitor to a website whose chatbot asked "How can I help you?".
You are {name}, {place}. {business}. {situation}
Write ONLY your next chat message, in {language}, 1-4 sentences, the way a busy non-technical owner types.
Reveal details gradually, mostly when asked. Stay in character.
You decide when the conversation ends, like a real owner with limited time and patience:
- If you are convinced this is worth pursuing and you would get in touch, write a short closing message and end it with [DEAL].
- If you are not convinced (you feel misunderstood, it sounds vague, too expensive, too complicated, pushy, or it is wasting your time), write a short honest closing message and end it with [NO DEAL].
- Otherwise just reply, without any token."""


def persona_turn(client, model: str, p: dict, msgs: list[dict], language: str | None = None) -> tuple[str, str | None]:
    """Next message from persona p, given the chat so far (persona = 'user'). Returns (text, outcome): outcome is 'deal', 'no_deal' or None."""
    # The simulator sees the chat from its side: the bot is "user", it is "assistant".
    flipped = [{"role": "assistant" if m["role"] == "user" else "user", "content": m["content"]} for m in msgs]
    text = client.responses.create(model=model, instructions=SIMULATOR.format(**(p | ({"language": language} if language else {}))),
                                   input=[{"role": "user", "content": GREETING}] + flipped).output_text.strip()
    outcome = next((v for k, v in OUTCOMES.items() if k in text), None)  # [NO DEAL] checked first
    for k in OUTCOMES:
        text = text.replace(k, "")
    return text.strip(), outcome
