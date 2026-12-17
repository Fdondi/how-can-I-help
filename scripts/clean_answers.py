"""Fix typos in Francesco's trainer answers before they are used as examples or training data.

Reads data/francesco/*.json (never modified), writes data/clean/*.json where each turn's
"francesco" is the cleaned text and "francesco_raw" the original. Already-cleaned turns are reused.
uv run scripts/clean_answers.py   (needs FOUNDRY_PROJECT_ENDPOINT, MODEL_DEPLOYMENT; az login)
"""
import json
import os
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

ROOT = Path(__file__).parent.parent
SRC, DST = ROOT / "data/francesco", ROOT / "data/clean"
PROMPT = """Fix spelling mistakes and typos in the user's text. Change nothing else: keep the wording, word choice,
technical terms, tone, sentence structure and punctuation style exactly as they are. Return only the corrected text."""

client = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential()).get_openai_client(max_retries=8)
DST.mkdir(parents=True, exist_ok=True)
for src in sorted(SRC.glob("*.json")):
    dst = DST / src.name
    done = {t["francesco_raw"]: t["francesco"] for t in json.loads(dst.read_text("utf-8"))["turns"]} if dst.exists() else {}
    session = json.loads(src.read_text("utf-8"))
    for t in session["turns"]:
        raw = t["francesco"]
        t["francesco_raw"] = raw
        t["francesco"] = done.get(raw) or client.responses.create(model=os.environ["MODEL_DEPLOYMENT"], instructions=PROMPT, input=raw).output_text.strip()
        if t["francesco"] != raw:
            print(f"{src.name}: {raw!r}\n{' ' * len(src.name)}  -> {t['francesco']!r}")
    dst.write_text(json.dumps(session, ensure_ascii=False, indent=1), "utf-8")
