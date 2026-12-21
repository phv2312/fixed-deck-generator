import json
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from decks.agents.models import SlideIssue
from decks.models.plan import Plan, PlannedSlide, PlannedSlideInput
from decks.models.slides import Slide
from decks.models.theme import ThemeName
from decks.models.upload import UploadManifest
from decks.slides.models import Issue, SlideHtml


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


class SlideBrief(BaseModel):
    """What the writer prompt says about the one slide to write."""

    slide_id: str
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
        return cls(
            slide_id=slide.id,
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
            is_first=number == 1 and not added,
            is_last=number == len(plan.slides) and not added,
            instruction=instruction,
            current_html=current_html,
            messages=messages or [],
            takeaways=takeaways or [],
        )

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
    attempts: int = 1

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.is_error]

    @property
    def ok(self) -> bool:
        return not self.errors

    def slide_issues(self, slide_id: str) -> list[SlideIssue]:
        return [SlideIssue.of(slide_id, i) for i in self.issues]


class MadeSlide(BaseModel):
    """One plan slide after its turn: the slide and the issues that remain."""

    slide: Slide
    issues: list[SlideIssue] = Field(default_factory=list)
    stood_in: bool = False


class CritiqueItem(BaseModel):
    """One defect that the reviewer sees in the picture of a slide."""

    where: str = Field(description="The element, named by its text.")
    problem: str = Field(description="What is wrong.")
    fix: str = Field(description="A concrete change in layout terms.")


class Critique(BaseModel):
    """The visual review of one slide: the defects that a reader sees."""

    issues: list[CritiqueItem] = Field(description="At most 5, the worst first. Empty when good.")

    def as_issues(self) -> list[Issue]:
        return [
            Issue(code="visual", message=f"{i.where}: {i.problem}. Fix: {i.fix}".strip())
            for i in self.issues
        ]


class CheckReport(BaseModel):
    """The issues of the deck or of one slide."""

    ok: bool
    issues: list[SlideIssue]

    @classmethod
    def of(cls, issues: list[SlideIssue]) -> Self:
        return cls(ok=not any(i.severity == "error" for i in issues), issues=issues)
