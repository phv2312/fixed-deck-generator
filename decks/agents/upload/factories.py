from decks.agents.engine import AgentSpec
from decks.agents.upload.prompts import UploadPrompts


def build_describe_agent() -> AgentSpec[None]:
    return AgentSpec[None](name="describe-picture", instructions=UploadPrompts().describe)
