from typing import get_args

import pytest

from decks.agents.services.checker import DeckChecker
from decks.builders import REGISTRY
from decks.builders.exceptions import TemplateNotFoundError
from decks.builders.templates import SlideTemplate, TemplateLibrary
from decks.models.elements import Text
from decks.models.theme import ThemeName

LIBRARY = TemplateLibrary()


def test_every_kind_has_a_template() -> None:
    assert {t.kind for t in LIBRARY.all()} == set(REGISTRY)


@pytest.mark.parametrize("theme", get_args(ThemeName))
@pytest.mark.parametrize("template", LIBRARY.all(), ids=lambda t: t.id)
def test_template_builds_without_layout_errors(template: SlideTemplate, theme: ThemeName) -> None:
    deck = LIBRARY.preview(template.id, theme)
    (slide,) = deck.slides
    assert slide.elements
    issues = DeckChecker().check_slide(slide, None, width=deck.width, height=deck.height)
    assert [i for i in issues if i.severity == "error"] == []
    assert not any(isinstance(e, Text) and e.text.startswith("image:") for e in slide.flat)


def test_unknown_template_is_an_error() -> None:
    with pytest.raises(TemplateNotFoundError):
        LIBRARY.get("nope")
