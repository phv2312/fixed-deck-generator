from pydantic_ai import Agent
from pydantic_ai.models import Model

from decks.agents.capabilities import ANSWER_CAPABILITIES
from decks.agents.upload.prompts import UploadPrompts


def build_describe_agent(model: Model) -> Agent[object, str]:
    return Agent(
        model,
        name="describe-picture",
        instructions=UploadPrompts().describe,
        capabilities=ANSWER_CAPABILITIES,
    )
