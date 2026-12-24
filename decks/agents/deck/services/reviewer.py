import asyncio
import io
from collections.abc import Mapping

import structlog
from PIL import Image
from pydantic_ai import Agent, BinaryImage, UsageLimits

from decks import limits
from decks.agents.deck.models import Review
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.exceptions import ModelRunError, ModelUnavailableError
from decks.agents.usage import BudgetCheck, RunTokens, UsageMeter
from decks.models.theme import ThemeName
from decks.slides.models import SlideHtml
from decks.slides.render import SlideRenderer

logger = structlog.get_logger()


class SlideReviewer:
    """Look at the rendered slide, like a reader, and judge it.

    The layout measure finds broken geometry. This review finds a wrong
    picture: a missing arrow, a drawing that does not match the brief, bad balance.
    """

    def __init__(
        self,
        agent: Agent[object, Review],
        renderer: SlideRenderer,
        prompts: DeckPrompts,
    ) -> None:
        self._agent = agent
        self._renderer = renderer
        self._prompts = prompts

    async def review(
        self,
        slide: SlideHtml,
        theme: ThemeName,
        brief: str,
        *,
        meter: UsageMeter,
        images: Mapping[str, str] | None = None,
        budget_check: BudgetCheck | None = None,
    ) -> Review | None:
        """The review of ``slide``, or ``None`` when the reviewer failed.

        ``images`` maps picture names to their data URIs.
        """
        png = await self._renderer.png(slide, theme, images=images)
        picture = BinaryImage(await asyncio.to_thread(self._smaller, png), media_type="image/png")
        text = self._prompts.review(brief)
        if budget_check is not None:
            await budget_check()
        try:
            result = await self._agent.run(
                [text, picture],
                usage_limits=UsageLimits(request_limit=limits.SCHEMA_ANSWER_TURNS.value),
            )
        except (ModelRunError, ModelUnavailableError) as error:
            meter.add_failed(error)
            kind = error.kind if isinstance(error, ModelRunError) else type(error).__name__
            logger.warning("review_failed", error=kind)
            return None
        meter.add(RunTokens.of(result.usage))
        review = result.output
        return review

    @staticmethod
    def _smaller(png: bytes) -> bytes:
        """``png`` at the width that the reviewer gets."""
        width = limits.REVIEW_PICTURE_WIDTH.value
        with Image.open(io.BytesIO(png)) as image:
            if image.width <= width:
                return png
            small = image.resize((width, round(image.height * width / image.width)))
        out = io.BytesIO()
        small.save(out, format="PNG")
        return out.getvalue()
