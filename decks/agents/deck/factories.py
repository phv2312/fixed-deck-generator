from agents import Agent, RunContextWrapper

from decks.agents.context import ProjectContext
from decks.agents.deck.models import Critique
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.examples import FewShotLibrary
from decks.agents.deck.tools import DECK_TOOLS
from decks.agents.upload.prompts import UploadPrompts


def build_deck_agent() -> Agent[ProjectContext]:
    prompts = DeckPrompts()

    async def instructions(ctx: RunContextWrapper[ProjectContext], _: Agent[ProjectContext]) -> str:
        repos = ctx.context.repos
        uploads = UploadPrompts().listing(await repos.assets.uploads())
        slides = [s.summary for s in (await repos.plan.get()).slides]
        return prompts.deck(slides=slides, uploads=uploads)

    return Agent[ProjectContext](name="deck", instructions=instructions, tools=[*DECK_TOOLS])


def build_slide_writer_agent() -> Agent[None]:
    """The agent that answers with the text of one ``<section>``."""
    prompts = DeckPrompts()
    return Agent[None](name="slide-writer", instructions=prompts.writer(FewShotLibrary().load()))


def build_slide_critic_agent() -> Agent[None]:
    """The agent that looks at the picture of a slide and answers with a ``Critique``."""
    return Agent[None](name="slide-critic", instructions=DeckPrompts().critic, output_type=Critique)
