from typing import Literal

from pydantic import BaseModel, Field

from decks.design import CONTENT_W, FIGURE_H
from decks.models.plan import ContentItem
from decks.models.theme import ThemeName

type VisualKind = Literal["diagram", "mockup"]
# Pixel size of every picture: the body of a `figure` slide under its title, above its caption.
PICTURE_SIZE: tuple[int, int] = (CONTENT_W, FIGURE_H)


class VisualRequest(BaseModel):
    """What the interview agent asks for. It must be self-contained: no chat history exists."""

    brief: str = Field(
        description=(
            "What the picture must explain. Name the message. Add every formula, label and short "
            "explanation that the picture must show, word for word: the picture carries them."
        )
    )
    focus: str | None = Field(
        default=None,
        description=(
            "The one box, step or area that carries the message of the slide. The picture "
            "draws it in the accent colour and everything else quietly."
        ),
    )
    rows: list[list[str]] = Field(default_factory=list, description="Table-like data rows.")
    stages: list[str] = Field(default_factory=list, description="Ordered steps of a flow.")
    items: list[ContentItem] = Field(default_factory=list, description="Labelled values.")


class VisualIssue(BaseModel):
    """One problem found in an SVG, with a suggested fix."""

    code: str
    severity: Literal["error", "warning"]
    message: str
    suggestion: str


class VisualResult(BaseModel):
    """Result of saving a visual. On failure ``ok`` is false and ``issues`` says why."""

    ok: bool
    id: str | None = None
    path: str | None = Field(default=None, description="Relative path, such as assets/v1.png.")
    alt: str | None = Field(
        default=None, description="What the picture shows. Match it to a slide."
    )
    width: int | None = None
    height: int | None = None
    issues: list[VisualIssue] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class VisualManifest(BaseModel):
    """Metadata of one saved asset. It is the ``<id>.json`` file next to the SVG and the PNG."""

    id: str
    kind: VisualKind
    alt: str
    theme: ThemeName
    warnings: list[str] = Field(default_factory=list)
    parent: str | None = Field(
        default=None, description="The id of the picture that an edit of it made this one from."
    )


class TextBox(BaseModel):
    """Bounding box of one text element, in pixels of the rendered picture."""

    text: str
    x: float
    y: float
    w: float
    h: float


class Measurement(BaseModel):
    """What Chrome reports about a rendered SVG."""

    boxes: list[TextBox] = Field(default_factory=list)
    painted: int = Field(default=0, description="Visible shapes and texts inside the frame.")
