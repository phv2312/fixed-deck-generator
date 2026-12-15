import base64
from collections.abc import Mapping

from agents import Agent, RunConfig, Runner
from agents.exceptions import AgentsException
from agents.items import TResponseInputItem

from decks.agents.deck.models import Critique
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.usage import BudgetCheck, UsageMeter
from decks.models.theme import ThemeName
from decks.slides.models import Issue, SlideHtml
from decks.slides.render import SlideRenderer

CRITIC_MAX_TURNS = 1  # the review is one answer
IMAGE_URL_PREFIX = "data:image/png;base64,"


class SlideCritic:
    """Look at the rendered slide, like a reader, and report what the rules cannot see.

    The static rules and the layout measure find broken geometry. This review finds a wrong
    picture: a missing arrow, a drawing that does not match the brief, bad balance.
    """

    def __init__(
        self,
        agent: Agent[None],
        renderer: SlideRenderer,
        prompts: DeckPrompts,
        run_config: RunConfig,
    ) -> None:
        self._agent = agent
        self._renderer = renderer
        self._prompts = prompts
        self._run_config = run_config

    async def review(
        self,
        slide: SlideHtml,
        theme: ThemeName,
        brief: str,
        *,
        meter: UsageMeter,
        images: Mapping[str, str] | None = None,
        budget_check: BudgetCheck | None = None,
    ) -> list[Issue]:
        """The visual issues of ``slide``. ``images`` maps picture names to their data URIs."""
        png = await self._renderer.png(slide, theme, images=images)
        url = IMAGE_URL_PREFIX + base64.b64encode(png).decode("ascii")
        message: list[TResponseInputItem] = [
            {
                "role": "user",
                "content": [
                    {"type": "input_text", "text": self._prompts.review(brief)},
                    {"type": "input_image", "image_url": url, "detail": "auto"},
                ],
            }
        ]
        if budget_check is not None:
            await budget_check()
        try:
            result = await Runner.run(
                self._agent, message, run_config=self._run_config, max_turns=CRITIC_MAX_TURNS
            )
        except AgentsException as error:
            meter.add_failed(error)
            return [
                Issue(code="critic-unreadable", message=type(error).__name__, severity="warning")
            ]
        meter.add(result.context_wrapper.usage)
        return result.final_output_as(Critique).as_issues()
