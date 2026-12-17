"""Publish agent/instructions.md (+ profile) as a new version of the Foundry agent.

uv run scripts/push_agent.py   (needs FOUNDRY_PROJECT_ENDPOINT, MODEL_DEPLOYMENT; az login)
"""
import os
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import PromptAgentDefinition
from azure.identity import DefaultAzureCredential

root = Path(__file__).parent.parent / "agent"
instructions = (root / "instructions.md").read_text("utf-8").replace("{{PROFILE}}", (root / "profile.md").read_text("utf-8"))

project = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
agent = project.agents.create_version(
    agent_name=os.environ.get("AGENT_NAME", "how-can-i-help"),
    definition=PromptAgentDefinition(model=os.environ["MODEL_DEPLOYMENT"], instructions=instructions),
    description="Helps small Swiss businesses find what to automate, and whether Francesco can help.",
)
print(agent.name, agent.version)
