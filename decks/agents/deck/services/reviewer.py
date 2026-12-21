import base64
import difflib
import re
from collections.abc import Mapping
from dataclasses import dataclass, field

import structlog
from agents import Agent, RunConfig, Runner
from agents.exceptions import AgentsException
from agents.items import TResponseInputItem
from openai import APIError

from decks.agents.deck.prompts import DeckPrompts
from decks.agents.usage import BudgetCheck, UsageMeter
from decks.models.review import Finding, Review, Verdict
from decks.models.theme import ThemeName
from decks.slides.models import SlideHtml
from decks.slides.render import SlideRenderer

logger = structlog.get_logger()

REVIEWER_MAX_TURNS = 1  # the review is one answer
IMAGE_URL_PREFIX = "data:image/png;base64,"


@dataclass
class ReviewSession:
    """The reviewer's own conversation about one slide, apart from that of the writer."""

    items: list[TResponseInputItem] = field(default_factory=list)  # empty: nothing was sent
    html: str = ""  # the slide as the reviewer saw it last
    open: list[Finding] = field(default_factory=list)  # the blocking findings of that slide


class SlideReviewer:
    """Look at the rendered slide, like a reader, and give a verdict on that exact version.

    The layout measure finds broken geometry. This review finds a wrong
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
        session: ReviewSession | None = None,
        images: Mapping[str, str] | None = None,
        budget_check: BudgetCheck | None = None,
    ) -> Verdict | None:
        """The verdict on ``slide``, or ``None`` when the reviewer failed.

        A new ``session`` gets the brief and the whole HTML. A used one gets only what changed and
        the open findings. ``images`` maps picture names to their data URIs.
        """
        session = session or ReviewSession()
        png = await self._renderer.png(slide, theme, images=images)
        url = IMAGE_URL_PREFIX + base64.b64encode(png).decode("ascii")
        text = (
            self._prompts.review_again(self._changes(session.html, slide.text), session.open)
            if session.items
            else self._prompts.review(brief, slide.text)
        )
        message: TResponseInputItem = {
            "role": "user",
            "content": [
                {"type": "input_text", "text": text},
                {"type": "input_image", "image_url": url, "detail": "auto"},
            ],
        }
        if budget_check is not None:
            await budget_check()
        try:
            result = await Runner.run(
                self._agent,
                [*session.items, message],
                run_config=self._run_config,
                max_turns=REVIEWER_MAX_TURNS,
            )
        except (AgentsException, APIError) as error:
            meter.add_failed(error)
            logger.warning("review_failed", error=type(error).__name__)
            return None
        meter.add(result.context_wrapper.usage)
        review = result.final_output_as(Review)
        session.items, session.html = result.to_input_list(), slide.text
        session.open = review.blocking
        return Verdict(
            hash=Verdict.hash_of(slide.text, theme),
            passed=review.passed,
            findings=review.findings,
        )

    @staticmethod
    def _changes(before: str, after: str) -> str:
        """The changed elements of the HTML, one on each line."""
        old, new = (re.sub(r">\s*<", ">\n<", html).splitlines() for html in (before, after))
        return "\n".join(list(difflib.unified_diff(old, new, lineterm="", n=0))[2:])
