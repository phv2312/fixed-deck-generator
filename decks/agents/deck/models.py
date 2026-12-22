import json
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from decks.agents.models import SlideIssue
from decks.models.plan import Plan, PlannedSlide, PlannedSlideInput
from decks.models.slides import Deck
from decks.models.theme import ThemeName
from decks.models.upload import UploadManifest
from decks.slides.models import Issue, SlideHtml

type FindingKind = Literal["fix", "ask", "note"]


class Finding(BaseModel):
    """One thing that the reviewer found on a slide."""

    kind: FindingKind = Field(
        description="`fix`: the writer can repair it. `ask`: only the user can decide. "
        "`note`: worth telling, but the slide can be shown as it is."
    )
    where: str = Field(description="The element, named by its text.")
    problem: str = Field(description="What is wrong. For `ask`, the question to the user.")
    fix: str = Field(description="A concrete change in layout terms. Empty when there is none.")

    @property
    def blocking(self) -> bool:
        return self.kind != "note"


class Review(BaseModel):
    """The answer of the reviewer about one slide."""

    passed: bool = Field(description="True only when no finding is `fix` or `ask`.")
    findings: list[Finding] = Field(description="At most 5, the worst first. Empty when good.")

    @property
    def blocking(self) -> list[Finding]:
        return [f for f in self.findings if f.blocking]

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.passed == bool(self.blocking):
            message = "a slide passes exactly when it has no `fix` and no `ask` finding"
            raise ValueError(message)
        return self


class OutlineItem(BaseModel):
    """One line of the deck outline that every slide prompt carries."""

    number: int
    title: str
    purpose: str


type ReportStatus = Literal[
    "finished", "needs_human", "waiting_for", "failed", "needs_orchestrator"
]


class Report(BaseModel):
    """What became of one slide task. A writer may answer with one instead of a ``<section>``."""

    model_config = ConfigDict(extra="forbid")

    status: ReportStatus
    reason: str = ""  # for ``needs_human`` it is the question
    slide_ids: list[str] = Field(default_factory=list)  # the slides to wait for

    @model_validator(mode="after")
    def _complete(self) -> Self:
        if self.status == "waiting_for" and not self.slide_ids:
            missing = "slide_ids"
        elif self.status != "finished" and not self.reason:
            missing = "reason"
        else:
            return self
        message = f"{self.status} needs {missing}"
        raise ValueError(message)

    @classmethod
    def of_reply(cls, reply: str) -> "Report | None":
        """The report that ``reply`` holds, or ``None`` when it is not a JSON object.

        Raise ``ValidationError`` for a JSON object that is not a report.
        """
        text = reply.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
        try:
            data = json.loads(text)
        except ValueError:
            return None
        return cls.model_validate(data) if isinstance(data, dict) else None


type SlideType = Literal["cover", "closing", "picture", "chart", "table", "diagram", "text"]


class SpawnOrder(BaseModel):
    """What the writers must do: every slide, some slides again, or new slides."""

    slide_ids: list[str] = Field(default_factory=list)  # empty with no new slide: every slide
    instruction: str = ""
    new_slides: list[PlannedSlideInput] = Field(default_factory=list)
    after_id: str | None = None
    request: str = ""  # the words of the user that asked for it

    @property
    def is_full(self) -> bool:
        return not (self.slide_ids or self.new_slides)

    def keeps(self, deck: Deck | None) -> list[str]:
        """The slides of ``deck`` that the user edited by hand and this order must leave.

        One is written again only when the order has words of the user, says what to change and
        names it. Naming every slide is a rebuild: an agent can do that on its own.
        """
        if deck is None:
            return []
        every = len(deck.slides) > 1 and {s.id for s in deck.slides} <= set(self.slide_ids)
        asked = self.request and self.instruction and not every
        return [i for i in deck.edited_ids if not (asked and i in self.slide_ids)]


class SlideBrief(BaseModel):
    """What the writer prompt says about the one slide to write."""

    slide_id: str
    slide_type: SlideType = "text"
    number: int
    total: int
    audience: str
    theme: ThemeName
    outline: list[OutlineItem]
    request: str = Field(description="The plan slide as JSON: its title, purpose, content.")
    picture: str | None = Field(description="File name of the picture that the slide must show.")
    picture_alt: str
    pictures: list[str] = Field(description="File names of every picture the slide may show.")
    is_first: bool
    is_last: bool
    instruction: str = Field(default="", description="A change request for a rewrite.")
    current_html: str = Field(default="", description="The slide to change, for a rewrite.")
    messages: list[str] = Field(default_factory=list, description="Words of the user, verbatim.")
    takeaways: list[str] = Field(default_factory=list, description="Of the slides it waits for.")
    directives: list[str] = Field(default_factory=list, description="Rules for every slide.")

    @classmethod
    def of(
        cls,
        plan: Plan,
        slide: PlannedSlide,
        uploads: list[UploadManifest],
        *,
        instruction: str = "",
        current_html: str = "",
        messages: list[str] | None = None,
        takeaways: list[str] | None = None,
        directives: list[str] | None = None,
    ) -> Self:
        """The brief of ``slide``. ``uploads`` are the pictures of the project."""
        index = next(i for i, s in enumerate(plan.slides) if s.id == slide.id)
        number = index + 1
        added = slide.added
        alts = {u.path: u.alt for u in uploads}
        names = [u.path.rsplit("/", 1)[-1] for u in uploads]
        picture = slide.picture
        if picture is not None and picture.name not in names:
            picture = None  # the upload is gone
        is_first = number == 1 and not added
        is_last = number == len(plan.slides) and not added
        return cls(
            slide_id=slide.id,
            slide_type=cls._type(slide, is_first=is_first, is_last=is_last),
            number=number,
            total=len(plan.slides),
            audience=plan.meta.get("audience", "general audience"),
            theme=plan.effective_theme,
            outline=[
                OutlineItem(number=i, title=s.title, purpose=s.purpose)
                for i, s in enumerate(plan.slides, start=1)
            ],
            request=cls._request(slide, number),
            picture=picture.name if picture is not None else None,
            picture_alt=alts.get(picture.path, "") if picture is not None else "",
            pictures=names,
            is_first=is_first,
            is_last=is_last,
            instruction=instruction,
            current_html=current_html,
            messages=messages or [],
            takeaways=takeaways or [],
            directives=directives or [],
        )

    @staticmethod
    def _type(slide: PlannedSlide, *, is_first: bool, is_last: bool) -> SlideType:
        """What the slide has to draw. The first mark that fits wins."""
        content = slide.content
        marks: tuple[tuple[SlideType, bool], ...] = (
            ("cover", is_first),
            ("closing", is_last),
            ("chart", bool(content.series)),
            ("diagram", bool(content.stages)),
            ("table", bool(content.rows)),
            ("picture", slide.picture is not None),
        )
        return next((kind for kind, fits in marks if fits), "text")

    @property
    def review_text(self) -> str:
        """What the reviewer judges the slide against: the plan, the change and the user's words."""
        rules = [f"Rule of the user for every slide: {d}" for d in self.directives]
        said = [f"The user said, which counts more than the plan: {m}" for m in self.messages]
        parts = [self.request, self.instruction, *rules, *said]
        return "\n\n".join(part for part in parts if part)

    @property
    def picture_names(self) -> set[str]:
        """The pictures that the writer and the review need: the one to show, those now shown."""
        shown = SlideHtml(text=self.current_html).asset_names
        return shown | {self.picture} if self.picture is not None else shown

    def picture_issues(self, slide: SlideHtml) -> list[Issue]:
        """The problems of the pictures that ``slide`` shows, against the pictures of the brief."""
        shown = slide.asset_names
        issues = [
            Issue(code="unknown-picture", message=f"assets/{name} is not a picture of this project")
            for name in sorted(shown - set(self.pictures))
        ]
        if self.picture is not None and self.picture not in shown:
            issues.append(
                Issue(
                    code="missing-picture",
                    message=f"the slide must show the picture assets/{self.picture}",
                )
            )
        return issues

    @staticmethod
    def _request(slide: PlannedSlide, number: int) -> str:
        """The slide as JSON for the prompt: empty fields and the picture path are dropped."""
        content = slide.content.model_dump(exclude={"image"}, exclude_defaults=True)
        head = {
            "number": number,
            "purpose": slide.purpose,
            "title": slide.title,
        }
        return json.dumps({**head, **content}, ensure_ascii=False, indent=2)


class FewShot(BaseModel):
    """An example for the prompt: the input of a slide and the HTML that answers it."""

    name: str
    input: str
    html: str


class WrittenSlide(BaseModel):
    """The slide that the writer kept, the issues that remain and the tries it took."""

    html: SlideHtml
    issues: list[Issue] = Field(default_factory=list)
    review: Review | None = None  # of the reviewer, for this HTML
    attempts: int = 1
    route: str = ""  # why its try used the deployment that it used

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.is_error]

    @property
    def ok(self) -> bool:
        return not self.errors


class CheckReport(BaseModel):
    """The issues of the deck or of one slide."""

    ok: bool
    issues: list[SlideIssue]

    @classmethod
    def of(cls, issues: list[SlideIssue]) -> Self:
        return cls(ok=not any(i.severity == "error" for i in issues), issues=issues)
