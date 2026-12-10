from agents import Agent, RunContextWrapper

from decks.agents.context import ProjectContext
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.tools import DECK_TOOLS
from decks.agents.picture_tools import set_slide_image
from decks.agents.services.slide_pictures import SlidePictures
from decks.agents.upload.prompts import UploadPrompts


def build_deck_agent() -> Agent[ProjectContext]:
    prompts = DeckPrompts()

    async def instructions(ctx: RunContextWrapper[ProjectContext], _: Agent[ProjectContext]) -> str:
        uploads = UploadPrompts().listing(await ctx.context.repos.assets.uploads())
        return prompts.deck(
            slides=await SlidePictures.from_context(ctx.context).outline(), uploads=uploads
        )

    return Agent[ProjectContext](
        name="deck", instructions=instructions, tools=[*DECK_TOOLS, set_slide_image]
    )
