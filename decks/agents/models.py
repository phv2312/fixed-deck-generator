from typing import Annotated, Literal

from pydantic import BaseModel, Field

from decks.models.build import Phase
from decks.models.plan import Plan
from decks.models.usage import ProjectUsage


class LayoutIssue(BaseModel):
    """One layout problem found on a slide, with a suggested fix."""

    code: Literal[
        "text_overflow",
        "out_of_bounds",
        "empty_slide",
        "number_mismatch",
    ]
    severity: Literal["error", "warning"]
    slide_id: str
    element_id: str | None = None
    message: str
    suggestion: str


class Question(BaseModel):
    """A question for the user, sent as the last step of a turn."""

    question: str
    options: list[str] | None = None
    allow_multiple: bool = False
    free_text: bool = True


class VarietyViolation(BaseModel):
    """A variety rule that the slide kinds break. ``slide_id`` is the slide to change."""

    slide_id: str
    message: str

    @property
    def line(self) -> str:
        return f"slide {self.slide_id}: {self.message}"


class _Event(BaseModel):
    """Base of the stream events. Each subclass declares its own ``type`` literal."""


class RunStarted(_Event):
    """A turn started in ``phase`` with ``agent``."""

    type: Literal["run_started"] = "run_started"
    agent: str
    phase: Phase


class Status(_Event):
    """A short progress message."""

    type: Literal["status"] = "status"
    message: str


class Token(_Event):
    """A piece of reply text."""

    type: Literal["token"] = "token"
    text: str


class ToolStarted(_Event):
    """A tool call began. Its arguments are not sent."""

    type: Literal["tool_started"] = "tool_started"
    name: str


class ToolFinished(_Event):
    """A tool call ended."""

    type: Literal["tool_finished"] = "tool_finished"
    name: str
    ok: bool = True


class QuestionEvent(_Event):
    """The agent asks the user a question. The turn ends after it."""

    type: Literal["question"] = "question"
    question: str
    options: list[str] | None = None
    allow_multiple: bool = False
    free_text: bool = True


class PlanUpdated(_Event):
    """The plan changed."""

    type: Literal["plan_updated"] = "plan_updated"
    revision: int
    slide_count: int
    missing: list[str]

    @classmethod
    def of(cls, plan: Plan) -> "PlanUpdated":
        return cls(revision=plan.revision, slide_count=len(plan.slides), missing=plan.missing)


class DeckProgress(_Event):
    """One slide of a generation finished."""

    type: Literal["deck_progress"] = "deck_progress"
    index: int
    total: int
    slide_id: str
    kind: str


class DeckReady(_Event):
    """A generation finished."""

    type: Literal["deck_ready"] = "deck_ready"
    built: int
    failed: list[str]
    warnings: list[str]


class UsageUpdated(_Event):
    """The tokens of the project after the turn. ``cached_input`` is a part of ``input``."""

    type: Literal["usage"] = "usage"
    budget: int
    input: int
    cached_input: int
    output: int
    total: int
    remaining: int
    percent: float

    @classmethod
    def of(cls, usage: ProjectUsage) -> "UsageUpdated":
        used = usage.used
        return cls(
            budget=usage.budget,
            input=used.input,
            cached_input=used.cached_input,
            output=used.output,
            total=used.total,
            remaining=usage.remaining,
            percent=usage.percent,
        )


class ErrorEvent(_Event):
    """The turn failed. ``code`` is the error class name."""

    type: Literal["error"] = "error"
    code: str
    message: str


class Done(_Event):
    """Last event of every stream."""

    type: Literal["done"] = "done"


type StreamEvent = Annotated[
    RunStarted
    | Status
    | Token
    | ToolStarted
    | ToolFinished
    | QuestionEvent
    | PlanUpdated
    | DeckProgress
    | DeckReady
    | UsageUpdated
    | ErrorEvent
    | Done,
    Field(discriminator="type"),
]
