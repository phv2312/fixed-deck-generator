import json
from collections.abc import Mapping
from functools import cached_property
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from decks.builders import REGISTRY, build_deck
from decks.builders.deck_spec import DeckSpec
from decks.builders.exceptions import TemplateNotFoundError
from decks.models.slides import Deck, Slide
from decks.models.theme import DEFAULT_THEME, ThemeName

BUILDERS_DIR = Path(__file__).parent
SAMPLE_GLOB = "*/*/sample*.json"


class SlideTemplate(BaseModel):
    """One sample slide. ``id`` is ``<kind>`` or ``<kind>.<variant>``."""

    id: str
    kind: str
    family: str
    title: str
    description: str
    spec: dict[str, Any]


class TemplateLibrary:
    def all(self) -> list[SlideTemplate]:
        return sorted(self._templates.values(), key=lambda t: (t.family, t.id))

    def get(self, template_id: str) -> SlideTemplate:
        template = self._templates.get(template_id)
        if template is None:
            raise TemplateNotFoundError(template_id)
        return template

    def slide(self, template_id: str, slide_id: str) -> Slide:
        slide = self.preview(template_id, DEFAULT_THEME).slides[0]
        return slide.model_copy(update={"id": slide_id})

    def preview(self, template_id: str, theme: ThemeName) -> Deck:
        spec = self.get(template_id).spec
        deck = build_deck(DeckSpec.model_validate({"theme": theme, "slides": [spec]}))
        return deck.with_slides(deck.slides)

    @cached_property
    def _templates(self) -> Mapping[str, SlideTemplate]:
        templates = (self._read(path) for path in BUILDERS_DIR.glob(SAMPLE_GLOB))
        return {template.id: template for template in templates}

    def _read(self, path: Path) -> SlideTemplate:
        kind = path.parent.name
        template_id = kind + path.stem.removeprefix("sample")
        data = json.loads(path.read_text(encoding="utf-8"))
        return SlideTemplate(id=template_id, kind=kind, family=REGISTRY.family_of(kind), **data)
