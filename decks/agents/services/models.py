import json
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

from decks.agents.models import LayoutIssue
from decks.models.elements import Chart, Element, Image, Shape, Table, Text
from decks.models.slides import Deck, Slide


class StylePatch(BaseModel):
    """Flat style change of one element. A field left as ``None`` stays as it is."""

    font_size: float | None = None
    bold: bool | None = None
    italic: bool | None = None
    underline: bool | None = None
    color: str | None = None
    font_family: str | None = None
    align: Literal["left", "center", "right"] | None = None
    valign: Literal["top", "middle", "bottom"] | None = None
    fill: str | None = None
    stroke: str | None = None
    opacity: float | None = None


class ElementView(BaseModel):
    """Short view of one element: id, type, text, box and style."""

    id: str
    type: str
    text: str | None = None
    bbox: tuple[float, float, float, float] | None = None
    style: dict[str, str] = Field(default_factory=dict)

    @classmethod
    def of(cls, element: Element) -> "ElementView":
        data = element.model_dump(exclude={"id", "type", "text", "x", "y", "w", "h", "children"})
        box = (
            (element.x, element.y, element.w, element.h)
            if isinstance(element, Text | Shape | Image | Table | Chart)
            else None
        )
        text = element.text[:80] if isinstance(element, Text) else None
        if isinstance(element, Table):
            data.pop("rows")
            text = json.dumps(element.rows, ensure_ascii=False)  # whole, so the agent can edit it
        style = {k: str(v) for k, v in data.items() if cls._is_set(v)}
        return cls(id=element.id, type=element.type, text=text, bbox=box, style=style)

    @staticmethod
    def _is_set(value: object) -> bool:
        """Return whether a style value is worth showing. ``0`` counts, ``False`` does not."""
        return value is not False and value not in (None, "", [], {})


class TableView(BaseModel):
    """The content of one table: every row, and what is highlighted."""

    rows: list[list[str]]
    header: bool
    highlight_row: int | None = Field(description="Counted from the first row below the header.")
    highlight_col: int | None

    @classmethod
    def of(cls, table: Table) -> "TableView":
        return cls(
            rows=table.rows,
            header=table.header,
            highlight_row=table.highlight_row,
            highlight_col=table.highlight_col,
        )


class SlideView(BaseModel):
    """Short view of one slide and its elements."""

    id: str
    kind: str
    elements: list[ElementView]


class TextFit(BaseModel):
    """How a text edit fits its box."""

    font_size: float = Field(description="The font size after the edit.")
    suggested_font_size: float | None = Field(
        description="The size that makes the text fit. None when the text already fits."
    )


class EditSummary(BaseModel):
    """What an edit tool tells the model: the element that changed and the issues of its slide."""

    element_id: str
    issues: list[LayoutIssue]
    fit: TextFit | None = None


class ElementChange(BaseModel):
    """An element after an edit, with the issues of its slide."""

    element: ElementView
    issues: list[LayoutIssue]
    fit: TextFit | None = None

    @property
    def summary(self) -> EditSummary:
        return EditSummary(element_id=self.element.id, issues=self.issues, fit=self.fit)


@dataclass(frozen=True)
class SlideLocation:
    deck: Deck
    slide: Slide
    index: int
