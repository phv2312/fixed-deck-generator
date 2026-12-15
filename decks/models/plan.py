import re
from typing import Self, get_args

from pydantic import BaseModel, Field

from decks.models.build import BUILD_PHASES, Phase
from decks.models.exceptions import InvalidSlideCountError, InvalidThemeError
from decks.models.theme import DEFAULT_THEME, ThemeName

REQUIRED_META = ("audience", "slide_count", "theme")

_UPLOAD_PATH = re.compile(r"(?:^|/)assets/(u\d+)\.(?:png|jpg)$")


class ImageRef(BaseModel):
    """A picture that the user uploaded to the project, such as ``assets/u2.png``."""

    id: str = Field(pattern=r"^u\d+$", description="Upload id, such as u2.")
    path: str = Field(description="Path in the project, such as assets/u2.png.")

    @classmethod
    def of_path(cls, path: str) -> "ImageRef | None":
        """The reference that ``path`` names, or ``None`` when it is not an upload path."""
        found = _UPLOAD_PATH.search(path)
        return None if found is None else cls(id=found.group(1), path=path)

    @property
    def name(self) -> str:
        """The file name, such as ``u2.png``. A slide shows it as ``assets/<name>``."""
        return self.path.rsplit("/", 1)[-1]


class ContentItem(BaseModel):
    """A labelled figure, such as a KPI."""

    label: str = Field(description="Item label, such as a KPI name.")
    value: str = Field(description="Item value, such as a figure or a short text.")


class ContentSeries(BaseModel):
    """One named data series of a chart."""

    name: str = Field(description="Series name.")
    values: list[float] = Field(description="One value per category.")


class ContentBlock(BaseModel):
    """Semantic content of a slide. It does not depend on one slide kind."""

    summary: str = Field(default="", description="One or two sentences of the key message.")
    points: list[str] = Field(default_factory=list, description="Bullet-style statements.")
    items: list[ContentItem] = Field(default_factory=list, description="Labelled figures or KPIs.")
    rows: list[list[str]] = Field(default_factory=list, description="Table-like data rows.")
    categories: list[str] = Field(
        default_factory=list, description="Category labels of the chart data series, in order."
    )
    series: list[ContentSeries] = Field(default_factory=list, description="Chart data series.")
    stages: list[str] = Field(default_factory=list, description="Ordered steps or phases.")
    image: str | None = Field(default=None, description="Image path or URL.")
    source: str | None = Field(default=None, description="Source note for the data.")


class PlannedSlidePatch(BaseModel):
    """Fields of a slide draft to change. A field left as ``None`` stays as it is."""

    kind: str | None = None
    purpose: str | None = None
    title: str | None = None
    content: ContentBlock | None = None


class PlannedSlide(BaseModel):
    """One slide of the plan: purpose, title, optional kind and semantic content."""

    id: str
    kind: str | None = None
    purpose: str
    title: str
    content: ContentBlock = Field(default_factory=ContentBlock)

    @property
    def summary(self) -> str:
        picture = f" (image: {self.content.image})" if self.content.image else ""
        return f"{self.id} [{self.kind or '?'}] {self.title} - {self.purpose}{picture}"

    @property
    def picture(self) -> ImageRef | None:
        """The uploaded picture of the slide, or ``None``."""
        return ImageRef.of_path(self.content.image) if self.content.image else None

    @property
    def as_text(self) -> str:
        return self.model_dump_json(include={"kind", "title", "content"})

    def patched(self, patch: PlannedSlidePatch) -> Self:
        changes = patch.model_dump(exclude_none=True, exclude={"content"})
        if patch.content is not None:
            changes["content"] = patch.content
        return self.model_copy(update=changes)


class PlannedSlideInput(BaseModel):
    """One slide to add to the plan: purpose, title, a layout hint and content."""

    purpose: str = Field(description="Why the slide exists.")
    title: str = Field(description="Slide title, a statement.")
    kind: str = Field(
        description=(
            "A free-text hint of the layout, such as cover, closing, comparison, flow or "
            "architecture. The slide writer may choose another layout."
        )
    )
    content: ContentBlock = Field(description="Semantic content of the slide.")


class Plan(BaseModel):
    """Everything collected before the build: theme, meta facts and slide drafts."""

    revision: int = 0
    approved: bool = False
    theme: ThemeName | None = None
    meta: dict[str, str] = Field(default_factory=dict)
    slides: list[PlannedSlide] = Field(default_factory=list)

    @property
    def effective_theme(self) -> ThemeName:
        return self.theme or DEFAULT_THEME

    @property
    def meta_gaps(self) -> list[str]:
        """Required facts that are not set. The theme is a field, not a ``meta`` entry."""
        values = {**self.meta, "theme": self.theme}
        return [key for key in REQUIRED_META if not values.get(key)]

    @property
    def missing(self) -> list[str]:
        gaps = self.meta_gaps
        if not self.slides:
            gaps.append("slides")
        return gaps

    @property
    def first_title(self) -> str:
        return self.slides[0].title.strip() if self.slides else ""

    @property
    def image_ids(self) -> set[str]:
        """Ids of the uploaded pictures that the slides use."""
        refs = (ImageRef.of_path(s.content.image) for s in self.slides if s.content.image)
        return {ref.id for ref in refs if ref is not None}

    def slide(self, slide_id: str) -> PlannedSlide | None:
        return next((s for s in self.slides if s.id == slide_id), None)

    @property
    def next_slide_id(self) -> str:
        numbers = [int(s.id[1:]) for s in self.slides if s.id[1:].isdigit()]
        return f"p{max(numbers, default=0) + 1}"

    def drafts_from(self, items: list[PlannedSlideInput]) -> list[PlannedSlide]:
        """Drafts with the next free ids, in order. The plan itself does not change."""
        first = int(self.next_slide_id[1:])
        return [
            PlannedSlide(
                id=f"p{first + offset}",
                kind=item.kind,
                purpose=item.purpose,
                title=item.title,
                content=item.content,
            )
            for offset, item in enumerate(items)
        ]

    # The four methods below expect that each id exists; the caller checks it first.
    # An unknown id raises ``ValueError`` from ``list.index``.

    def with_slides_inserted(self, drafts: list[PlannedSlide], after_id: str | None) -> Self:
        """Insert after ``after_id``, or at the end when it is ``None``."""
        position = len(self.slides) if after_id is None else self._position(after_id) + 1
        slides = [*self.slides[:position], *drafts, *self.slides[position:]]
        return self.model_copy(update={"slides": slides})

    def with_slide_replaced(self, draft: PlannedSlide) -> Self:
        slides = [draft if s.id == draft.id else s for s in self.slides]
        return self.model_copy(update={"slides": slides})

    def without_slide(self, slide_id: str) -> Self:
        return self.model_copy(update={"slides": [s for s in self.slides if s.id != slide_id]})

    def with_slide_moved(self, slide_id: str, after_id: str | None) -> Self:
        """Move after ``after_id``, or to the start when it is ``None``."""
        moved = self.slides[self._position(slide_id)]
        rest = self.without_slide(slide_id)
        if after_id is None:
            return rest.model_copy(update={"slides": [moved, *rest.slides]})
        return rest.with_slides_inserted([moved], after_id)

    def _position(self, slide_id: str) -> int:
        return [s.id for s in self.slides].index(slide_id)

    def phase(self, stored: Phase) -> Phase:
        """The phase of the project. ``stored`` is the phase that the build wrote."""
        if stored in BUILD_PHASES:
            return stored
        if self.approved:
            return "approved"
        if self.revision == 0:
            return "draft"
        return "interviewing" if self.missing else "review"

    def add_meta(self, key: str, value: str) -> Self:
        if key == "theme":
            allowed = list(get_args(ThemeName))
            if value not in allowed:
                raise InvalidThemeError(value, allowed)
            return self.model_copy(update={"theme": value})
        if key == "slide_count" and not (value.isdecimal() and int(value) > 0):
            raise InvalidSlideCountError(value)
        return self.model_copy(update={"meta": {**self.meta, key: value}})

    def remove_meta(self, key: str) -> Self:
        if key == "theme":
            return self.model_copy(update={"theme": None})
        return self.model_copy(update={"meta": {k: v for k, v in self.meta.items() if k != key}})
