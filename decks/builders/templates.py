"""The library of sample slides. Each sample is a JSON file in ``samples/``."""

import json
from collections.abc import Mapping
from functools import cached_property
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from decks.builders import REGISTRY, build_deck
from decks.builders.exceptions import TemplateNotFoundError
from decks.models.slides import Deck, DeckSpec, Slide
from decks.models.theme import DEFAULT_THEME, ThemeName

SAMPLES_DIR = Path(__file__).parent / "samples"


class SlideTemplate(BaseModel):
    """One sample slide. ``id`` is ``<kind>`` or ``<kind>.<variant>``."""

    id: str
    kind: str
    family: str
    title: str
    description: str
    spec: dict[str, Any]


class TemplateLibrary:
    """Read the sample slides and build them. The files are read once."""

    def all(self) -> list[SlideTemplate]:
        """Return every template, sorted by family and then by id."""
        return sorted(self._templates.values(), key=lambda t: (t.family, t.id))

    def get(self, template_id: str) -> SlideTemplate:
        """Return one template.

        Raises:
            TemplateNotFoundError: If no template has this id.
        """
        template = self._templates.get(template_id)
        if template is None:
            raise TemplateNotFoundError(template_id)
        return template

    def slide(self, template_id: str, slide_id: str) -> Slide:
        """Build the sample slide of a template."""
        slide = self.preview(template_id, DEFAULT_THEME).slides[0]
        return slide.model_copy(update={"id": slide_id})

    def preview(self, template_id: str, theme: ThemeName) -> Deck:
        """Return a deck that holds only the sample slide, in ``theme``."""
        spec = self.get(template_id).spec
        deck = build_deck(DeckSpec.model_validate({"theme": theme, "slides": [spec]}))
        return deck.with_slides(deck.slides)

    @cached_property
    def _templates(self) -> Mapping[str, SlideTemplate]:
        return {path.stem: self._read(path) for path in SAMPLES_DIR.glob("*.json")}

    def _read(self, path: Path) -> SlideTemplate:
        kind = path.stem.split(".")[0]
        data = json.loads(path.read_text(encoding="utf-8"))
        return SlideTemplate(id=path.stem, kind=kind, family=REGISTRY.family_of(kind), **data)
