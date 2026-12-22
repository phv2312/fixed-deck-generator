import asyncio
import base64
import difflib
import io
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import cast

import structlog
from agents import Agent
from agents.items import TResponseInputItem
from openai import APIError
from PIL import Image

from decks import limits
from decks.agents.deck.models import Finding, Review
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.engine import AgentEngine
from decks.agents.exceptions import ModelRunError, ModelUnavailableError
from decks.agents.usage import BudgetCheck, UsageMeter
from decks.models.theme import ThemeName
from decks.slides.models import SlideHtml
from decks.slides.render import SlideRenderer

logger = structlog.get_logger()

IMAGE_URL_PREFIX = "data:image/png;base64,"


@dataclass
class ReviewSession:
    """What the reviewer keeps about one slide from one look to the next."""

    html: str = ""  # the slide as the reviewer saw it last. Empty: it saw none
    open: list[Finding] = field(default_factory=list)  # the blocking findings of that slide


class SlideReviewer:
    """Look at the rendered slide, like a reader, and judge it.

    The layout measure finds broken geometry. This review finds a wrong
    picture: a missing arrow, a drawing that does not match the brief, bad balance.
    """

    def __init__(
        self,
        agent: Agent[None],
        renderer: SlideRenderer,
        prompts: DeckPrompts,
        engine: AgentEngine,
    ) -> None:
        self._agent = agent
        self._renderer = renderer
        self._prompts = prompts
        self._engine = engine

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
    ) -> Review | None:
        """The review of ``slide``, or ``None`` when the reviewer failed.

        Each look is a new request with the brief and the picture. A used ``session`` adds what
        changed and the open findings, and not the earlier looks. ``images`` maps picture names to
        their data URIs.
        """
        session = session or ReviewSession()
        png = await self._renderer.png(slide, theme, images=images)
        url = IMAGE_URL_PREFIX + base64.b64encode(
            await asyncio.to_thread(self._smaller, png)
        ).decode("ascii")
        text = (
            self._prompts.review_again(brief, self._changes(session.html, slide.text), session.open)
            if session.html
            else self._prompts.review(brief)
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
            answer = await self._engine.ask(self._agent, [message])
        except (ModelRunError, ModelUnavailableError, APIError) as error:
            meter.add_failed(error)
            kind = error.kind if isinstance(error, ModelRunError) else type(error).__name__
            logger.warning("review_failed", error=kind)
            return None
        meter.add(answer.usage)
        review = cast(Review, answer.output)
        session.html = slide.text
        session.open = review.blocking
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

    @staticmethod
    def _changes(before: str, after: str) -> str:
        """The changed elements of the HTML, one on each line."""
        old, new = (re.sub(r">\s*<", ">\n<", html).splitlines() for html in (before, after))
        return "\n".join(list(difflib.unified_diff(old, new, lineterm="", n=0))[2:])
