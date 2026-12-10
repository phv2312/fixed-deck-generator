from dataclasses import dataclass

from decks.agents.services.deck_editor import DeckEditor
from decks.models.theme import ThemeName
from decks.repos import AssetRepository
from decks.visuals.service import VisualService


@dataclass
class ElementContext:
    """One AI edit: the element, and the services that its tools use.

    A tool takes no slide or element id. It acts on ``element_id`` only, so the agent cannot
    change another element.
    """

    assets: AssetRepository
    editor: DeckEditor
    visuals: VisualService
    slide_id: str
    element_id: str
    theme: ThemeName
    parent_visual: str | None = None
