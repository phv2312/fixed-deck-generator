from agents import Agent

from decks.agents.context import ProjectContext
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.tools import DECK_TOOLS


def build_deck_agent() -> Agent[ProjectContext]:
    """Create the deck agent. The model comes from the ``RunConfig`` of the run."""
    return Agent[ProjectContext](
        name="deck", instructions=DeckPrompts().deck, tools=list(DECK_TOOLS)
    )
