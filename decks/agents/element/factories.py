from decks.agents.element.prompts import ElementPrompts
from decks.agents.engine import AgentSpec


def build_element_agent() -> AgentSpec[None]:
    """The agent that answers with the new HTML of one element."""
    return AgentSpec[None](name="edit-element", instructions=ElementPrompts().edit)
