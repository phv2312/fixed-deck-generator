from typing import Annotated, Literal, Self

from fastapi import Path
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from decks.limits import ELEMENT_HTML_CHARS, INSTRUCTION_CHARS, SLIDE_HTML_CHARS
from decks.models.slides import Deck
from decks.models.theme import ThemeName

AI_NEEDS_INSTRUCTION = "mode ai needs an instruction"
SlideIndex = Annotated[int, Path(ge=0, description="Slide position, counted from 0.")]
BaseRevision = Annotated[
    int,
    Field(
        ge=0,
        description=(
            "The deck revision that the client saw. The edit fails with `StaleDeckRevisionError` "
            "when the saved deck is newer."
        ),
        examples=[7],
    ),
]
Text = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=INSTRUCTION_CHARS.value),
]


class SlideRefResponse(BaseModel):
    """One slide of the deck. Its HTML has its own endpoint."""

    id: str = Field(
        description="Slide id. It is the id of the plan slide and stays when slides move."
    )


class DeckResponse(BaseModel):
    """The built deck for the editor."""

    revision: int = Field(description="Deck revision. It grows with each edit.")
    theme: ThemeName = Field(description="Theme of the deck.")
    slides: list[SlideRefResponse] = Field(description="The slides, in order.")

    @classmethod
    def from_deck(cls, deck: Deck) -> Self:
        return cls(
            revision=deck.revision,
            theme=deck.theme,
            slides=[SlideRefResponse(id=slide.id) for slide in deck.slides],
        )


class SlideSave(BaseModel):
    """Request body to replace the HTML of one slide."""

    model_config = ConfigDict(extra="forbid")

    html: Annotated[str, StringConstraints(min_length=1, max_length=SLIDE_HTML_CHARS.value)] = (
        Field(
            description='The slide: one `<section class="slide">` element.',
        )
    )
    base_revision: BaseRevision


class SlidePreviewBody(BaseModel):
    """Request body to show a slide that is not saved yet."""

    model_config = ConfigDict(extra="forbid")

    html: Annotated[str, StringConstraints(min_length=1, max_length=SLIDE_HTML_CHARS.value)] = (
        Field(
            description='One `<section class="slide">` element, as a task of the run has it.',
        )
    )
    number: int = Field(default=1, ge=1, description="The page number to show, from 1.")


class SlideAdd(BaseModel):
    """Request body to add a slide."""

    model_config = ConfigDict(extra="forbid")

    mode: Literal["blank", "duplicate", "ai"] = Field(
        description=(
            "`blank` adds a plain slide, `duplicate` copies the slide before the new position, "
            "`ai` writes a slide from `instruction`."
        )
    )
    index: int = Field(ge=0, description="Where the new slide goes, counted from 0.")
    instruction: Text | None = Field(
        default=None, description="What the slide must say. Required for `ai`, ignored otherwise."
    )
    base_revision: BaseRevision

    @model_validator(mode="after")
    def _ai_needs_an_instruction(self) -> Self:
        if self.mode == "ai" and self.instruction is None:
            raise ValueError(AI_NEEDS_INSTRUCTION)
        return self


class SlideMove(BaseModel):
    """Request body to move a slide."""

    model_config = ConfigDict(extra="forbid")

    to: int = Field(ge=0, description="The new position of the slide, counted from 0.")
    base_revision: BaseRevision


class ElementAiEdit(BaseModel):
    """Request body to change one element of a slide with the AI."""

    model_config = ConfigDict(extra="forbid")

    outer_html: Annotated[
        str, StringConstraints(min_length=1, max_length=ELEMENT_HTML_CHARS.value)
    ] = Field(description="The HTML of the element, with its own tag.")
    instruction: Text = Field(description="What to change.")


class ElementAiEditResponse(BaseModel):
    """The element after the AI edit. The server saves nothing."""

    outer_html: str = Field(description="The new HTML of the element.")
