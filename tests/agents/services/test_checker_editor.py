import json

import pytest
from agents.testing import ScriptedModel, assistant_message

from decks.agents.deck.services.generator import DeckGenerator
from decks.agents.exceptions import (
    ElementNotFoundError,
    StyleNotSupportedError,
)
from decks.agents.services.deck_editor import DeckEditor
from decks.agents.services.models import StylePatch
from decks.models.elements import Shape, Text
from decks.models.plan import Plan
from decks.models.slides import Slide
from decks.repos import Repos
from decks.text_metrics import TextMetrics
from tests.agents.conftest import make_context


def _slide(*elements: Text | Shape) -> Slide:
    return Slide(id="p1", family="layout", kind="cards", elements=list(elements))


def test_fit_font_size_shrinks_to_scale() -> None:
    size = TextMetrics().fit_font_size("word " * 30, 36, (300, 100)).size
    assert size < 36
    assert size in {12, 14, 16, 18, 22, 28}


async def _deck(repos: Repos, approved_plan: Plan) -> Repos:
    await repos.plan.save(approved_plan.model_copy(update={"slides": approved_plan.slides[:1]}))
    spec = {
        "type": "cards",
        "title": "One",
        "takeaway": "k",
        "cards": [{"heading": "A", "text": "Revenue grew 42%"}, {"heading": "B", "text": "x"}],
    }
    model = ScriptedModel([[assistant_message(json.dumps(spec))]])
    await DeckGenerator.from_context(make_context(repos, model)).generate(await repos.plan.get())
    return repos


async def test_editor_style_and_text(repos: Repos, approved_plan: Plan) -> None:
    await _deck(repos, approved_plan)
    editor = DeckEditor(repos.plan, repos.deck)
    view = await editor.read_slide("p1")
    text_id = next(e.id for e in view.elements if e.type == "text")
    change = await editor.update_element("p1", text_id, StylePatch(bold=True, underline=True))
    assert change.element.style["underline"] == "True"
    result = await editor.set_text("p1", text_id, "word " * 400)
    assert result.fit is not None
    assert result.fit.suggested_font_size is not None
    assert (await repos.deck.get()).revision == 3


async def test_editor_rejects_unsupported_style(repos: Repos, approved_plan: Plan) -> None:
    await _deck(repos, approved_plan)
    editor = DeckEditor(repos.plan, repos.deck)
    text_id = next(e.id for e in (await editor.read_slide("p1")).elements if e.type == "text")
    with pytest.raises(StyleNotSupportedError):
        await editor.update_element("p1", text_id, StylePatch(fill="primary"))
    with pytest.raises(ElementNotFoundError):
        await editor.update_element("p1", "nope", StylePatch(bold=True))
