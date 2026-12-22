from agents import Agent, RunContextWrapper

from decks.agents.context import ProjectContext
from decks.agents.deck.models import Review
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.examples import FewShotLibrary
from decks.agents.deck.tools import DECK_TOOLS
from decks.agents.engine import AgentSpec
from decks.agents.upload.prompts import UploadPrompts


def build_deck_agent() -> Agent[ProjectContext]:
    prompts = DeckPrompts()

    async def instructions(ctx: RunContextWrapper[ProjectContext], _: Agent[ProjectContext]) -> str:
        uploads = await ctx.context.repos.assets.uploads()
        return prompts.deck(uploads=UploadPrompts().listing(uploads))

    return Agent[ProjectContext](name="deck", instructions=instructions, tools=[*DECK_TOOLS])


def build_slide_writer_agent() -> AgentSpec[None]:
    """The agent that answers with the text of one ``<section>``."""
    prompts = DeckPrompts()
    return AgentSpec[None](
        name="slide-writer", instructions=prompts.writer(FewShotLibrary().load())
    )


def build_decision_agent() -> AgentSpec[None]:
    """The agent that answers one closed question with one word. It has no tools."""
    return AgentSpec[None](name="decision", instructions="Answer the question with one word.")


def build_slide_reviewer_agent() -> AgentSpec[None]:
    """The agent that looks at a slide and answers with a ``Review``. It has no tools."""
    return AgentSpec[None](
        name="slide-reviewer", instructions=DeckPrompts().reviewer, output_type=Review
    )
