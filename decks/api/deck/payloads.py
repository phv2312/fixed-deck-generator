from typing import Annotated, Any, Literal, Self

from fastapi import Path
from pydantic import BaseModel, ConfigDict, Field

from decks.agents.models import LayoutIssue
from decks.agents.services.slide_ops import NewSlide, OpsResult
from decks.api.deck.models import DeckInfo, EditResult, ElementInfo, NewKind, SlideInfo
from decks.models.slides import ZMove
from decks.models.theme import ThemeName

ElementId = Annotated[
    str,
    Path(
        pattern=r"^[A-Za-z0-9_-]{1,64}$",
        description="Element id, as the deck response gives it.",
        examples=["s3e2"],
    ),
]
SlideId = Annotated[
    str,
    Path(
        pattern=r"^[A-Za-z0-9_-]{1,64}$",
        description="Slide id, as the deck response gives it. It stays when slides move.",
        examples=["p3"],
    ),
]
SlideIndex = Annotated[int, Path(ge=0, description="Slide position, counted from 0.")]
BaseRevision = Field(
    default=None,
    description=(
        "The deck revision that the client saw. The edit fails with `StaleDeckRevisionError` "
        "when the saved deck is newer. Leave it out to skip the check."
    ),
    examples=[7],
)


class ElementResponse(BaseModel):
    """One element: its box for an overlay, its fields, and the fields that an edit may change."""

    id: str = Field(description="Element id. The rendered HTML has it in `data-element-id`.")
    type: Literal["text", "shape", "image", "table", "chart", "polygon", "line", "group"] = Field(
        description="Element type."
    )
    parent_id: str | None = Field(description="Id of the group that holds it, or null.")
    z: int = Field(description="Position in the render order of the slide. Higher is on top.")
    x: float = Field(
        description="Left edge in canvas units. For a line, polygon, or group: the box."
    )
    y: float = Field(description="Top edge in canvas units.")
    w: float = Field(description="Width in canvas units.")
    h: float = Field(description="Height in canvas units.")
    props: dict[str, Any] = Field(
        description="The type-specific fields, such as `text`, `font_size`, `fill` or `rows`."
    )
    editable: list[str] = Field(description="Names of the fields that an edit may change.")

    @classmethod
    def from_info(cls, info: ElementInfo) -> Self:
        """Build the response from a domain element."""
        x, y, w, h = info.box
        return cls(
            id=info.id,
            type=info.type,  # ty: ignore[invalid-argument-type]
            parent_id=info.parent_id,
            z=info.z,
            x=x,
            y=y,
            w=w,
            h=h,
            props=info.props,
            editable=info.editable,
        )


class SlideResponse(BaseModel):
    """One slide with its elements in render order."""

    index: int = Field(description="Position of the slide, counted from 0.")
    id: str = Field(description="Slide id. It is the id of the plan slide.")
    kind: str = Field(description="Slide kind.")
    title: str | None = Field(description="Title of the plan slide, or null without a plan.")
    revision: str = Field(
        description=(
            "Short hash of what the slide page shows. It changes only when this slide, or the "
            "look of the deck, changes, so a client reloads only the slides whose hash changed."
        )
    )
    elements: list[ElementResponse] = Field(description="Elements, group children after the group.")

    @classmethod
    def from_info(cls, info: SlideInfo) -> Self:
        """Build the response from a domain slide."""
        return cls(
            index=info.index,
            id=info.id,
            kind=info.kind,
            title=info.title,
            revision=info.revision,
            elements=[ElementResponse.from_info(e) for e in info.elements],
        )


class DeckResponse(BaseModel):
    """The built deck for the editor."""

    revision: int = Field(description="Deck revision. It grows with each edit.")
    theme: ThemeName = Field(description="Theme of the deck.")
    width: int = Field(description="Canvas width in canvas units.")
    height: int = Field(description="Canvas height in canvas units.")
    slides: list[SlideResponse] = Field(description="The slides, in order.")

    @classmethod
    def from_info(cls, info: DeckInfo) -> Self:
        """Build the response from a domain deck."""
        return cls(
            revision=info.revision,
            theme=info.theme,
            width=info.width,
            height=info.height,
            slides=[SlideResponse.from_info(s) for s in info.slides],
        )


class IssueResponse(BaseModel):
    """One layout problem on the edited slide."""

    code: str = Field(description="Kind of problem, such as `text_overflow` or `out_of_bounds`.")
    severity: Literal["error", "warning"] = Field(description="How serious it is.")
    element_id: str | None = Field(description="The element that has the problem, if any.")
    message: str = Field(description="English text for a developer.")
    suggestion: str = Field(description="English text for a developer.")

    @classmethod
    def from_issue(cls, issue: LayoutIssue) -> Self:
        """Build the response from a domain issue."""
        return cls(
            code=issue.code,
            severity=issue.severity,
            element_id=issue.element_id,
            message=issue.message,
            suggestion=issue.suggestion,
        )


class EditResponse(BaseModel):
    """The result of an edit."""

    revision: int = Field(description="The new deck revision.")
    element: ElementResponse | None = Field(
        description="The element after the edit. Null after a delete."
    )
    issues: list[IssueResponse] = Field(description="Layout problems on the edited slide.")

    @classmethod
    def from_result(cls, result: EditResult) -> Self:
        """Build the response from a domain result."""
        return cls(
            revision=result.revision,
            element=ElementResponse.from_info(result.element) if result.element else None,
            issues=[IssueResponse.from_issue(i) for i in result.issues],
        )


class ElementUpdate(BaseModel):
    """Request body to change fields of one element."""

    model_config = ConfigDict(extra="forbid")

    base_revision: int | None = BaseRevision
    changes: dict[str, Any] = Field(
        description=(
            "Fields to change. Each name must be in the `editable` list of the element. "
            "Use `x`, `y`, `w`, `h` to move and resize a text, shape, image, table or chart."
        ),
        examples=[{"x": 120, "y": 80, "font_size": 28, "bold": True}],
    )


class ElementAiEdit(BaseModel):
    """Request body to edit an element with AI."""

    model_config = ConfigDict(extra="forbid")

    base_revision: int | None = BaseRevision
    instruction: str = Field(
        min_length=1,
        max_length=2000,
        description="What to change, in the words of the user.",
        examples=["Add a row for Q4 with 120 and 15%"],
    )


class ElementCreate(BaseModel):
    """Request body to add an element to a slide."""

    model_config = ConfigDict(extra="forbid")

    base_revision: int | None = BaseRevision
    kind: NewKind = Field(description="Type of the new element.")
    props: dict[str, Any] = Field(
        default_factory=dict,
        description="Fields that replace the defaults. An image needs `src`.",
        examples=[{"text": "Hello", "x": 100, "y": 200}],
    )


class ElementDuplicate(BaseModel):
    """Request body to copy an element."""

    model_config = ConfigDict(extra="forbid")

    base_revision: int | None = BaseRevision


class ElementOrder(BaseModel):
    """Request body to change the stacking order of an element."""

    model_config = ConfigDict(extra="forbid")

    base_revision: int | None = BaseRevision
    move: ZMove = Field(description="One step up or down, or to the top or the bottom.")


class SlideCreate(BaseModel):
    """Request body to add a slide from a template."""

    model_config = ConfigDict(extra="forbid")

    base_revision: int | None = BaseRevision
    template_id: str = Field(
        min_length=1, max_length=64, description="Id from the template list.", examples=["table"]
    )
    after_id: str | None = Field(
        default=None,
        max_length=64,
        description="Id of the slide that the new slide follows. Null adds it at the end.",
        examples=["p2"],
    )

    def to_new_slide(self) -> NewSlide:
        """Return the domain request."""
        return NewSlide(template_id=self.template_id, after_id=self.after_id)


class SlideRef(BaseModel):
    """The id and the position of one slide."""

    id: str = Field(description="Slide id.")
    index: int = Field(description="Position, counted from 0.")

    @classmethod
    def list_of(cls, slide_ids: list[str]) -> list[Self]:
        """Return the references of slides given in their order."""
        return [cls(id=slide_id, index=i) for i, slide_id in enumerate(slide_ids)]


class SlidesResponse(BaseModel):
    """The slides of the deck after one was removed."""

    revision: int = Field(description="The new deck revision.")
    slides: list[SlideRef] = Field(description="Every slide of the deck, in order.")
    variety: list[str] = Field(description="Advice on the mix of slide kinds. It blocks nothing.")

    @classmethod
    def from_result(cls, result: OpsResult) -> Self:
        """Build the response from a domain result."""
        return cls(
            revision=result.revision,
            slides=SlideRef.list_of(result.slide_ids),
            variety=result.variety,
        )


class SlideCreatedResponse(SlidesResponse):
    """The slides of the deck after one was added."""

    slide_id: str = Field(description="Id of the new slide.")

    @classmethod
    def from_result(cls, result: OpsResult) -> Self:
        """Build the response from a domain result."""
        return cls(
            revision=result.revision,
            slide_id=result.slide_id,
            slides=SlideRef.list_of(result.slide_ids),
            variety=result.variety,
        )
