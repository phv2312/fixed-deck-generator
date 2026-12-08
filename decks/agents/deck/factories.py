from agents import Agent

from decks.agents.context import ProjectContext
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.tools import DECK_TOOLS


def build_deck_agent() -> Agent[ProjectContext]:
    return Agent[ProjectContext](
        name="deck", instructions=DeckPrompts().deck, tools=list(DECK_TOOLS)
    )
