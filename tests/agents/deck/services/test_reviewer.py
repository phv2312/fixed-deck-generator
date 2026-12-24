import io
import json
from unittest.mock import AsyncMock, create_autospec

from PIL import Image
from pydantic_ai import BinaryImage
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import UserPromptPart

from decks.agents.deck.factories import build_slide_reviewer_agent
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.reviewer import SlideReviewer
from decks.agents.usage import UsageMeter
from decks.slides.models import SlideHtml
from decks.slides.render import SlideRenderer
from tests.agents.deck.conftest import SECTION
from tests.agents.scripted import ScriptedModel


def picture(width: int, height: int) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), "white").save(out, format="PNG")
    return out.getvalue()


def review(*kinds: str) -> str:
    findings = [{"kind": k, "where": "title", "problem": f"{k} it", "fix": "do"} for k in kinds]
    return json.dumps({"passed": set(kinds) <= {"note"}, "findings": findings})


def make_reviewer(model: ScriptedModel) -> SlideReviewer:
    renderer = create_autospec(SlideRenderer, instance=True)
    renderer.png = AsyncMock(return_value=picture(1280, 720))
    return SlideReviewer(build_slide_reviewer_agent(model), renderer, DeckPrompts())


async def test_the_brief_and_a_smaller_picture_go_to_the_model() -> None:
    model, meter = ScriptedModel([review("fix")]), UsageMeter()

    found = await make_reviewer(model).review(
        SlideHtml(text=SECTION), "green", "the brief", meter=meter
    )

    assert found is not None
    assert not found.passed
    prompt = next(p for p in model.calls[0][-1].parts if isinstance(p, UserPromptPart))
    text, image = prompt.content
    assert "the brief" in str(text)
    assert isinstance(image, BinaryImage)
    with Image.open(io.BytesIO(image.data)) as sent:
        assert sent.size == (960, 540)
    assert meter.total.requests == 1


async def test_a_failed_review_gives_no_review() -> None:
    model = ScriptedModel([ModelHTTPError(503, "m")])

    found = await make_reviewer(model).review(
        SlideHtml(text=SECTION), "green", "b", meter=UsageMeter()
    )

    assert found is None
