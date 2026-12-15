from agents import Agent

from decks.agents.element.prompts import ElementPrompts


def build_element_agent() -> Agent[None]:
    """The agent that answers with the new HTML of one element."""
    return Agent[None](name="edit-element", instructions=ElementPrompts().edit)
