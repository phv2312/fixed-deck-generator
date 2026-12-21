from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from decks.jobs.models import HoldCode, Question, Run, RunStatus, SlideTask, TaskStatus
from decks.limits import MESSAGE_CHARS


class SlideTaskResponse(BaseModel):
    """One slide of a run."""

    slide_id: str = Field(description="Id of the slide in the plan.")
    status: TaskStatus = Field(description="How far the slide is.")
    hold: HoldCode | None = Field(description="Why the slide is held, or null.")
    html: str | None = Field(description="The written slide, as a preview, or null.")
    reason: str = Field(description="What the writer or the server reported, or empty.")
    rule: str = Field(description="The rule that last said whose turn the slide is.")
    route: str = Field(description="Why the writer used its model deployment, or empty.")

    @classmethod
    def from_task(cls, task: SlideTask) -> Self:
        html = task.made.slide.html if task.made else None
        return cls(
            slide_id=task.slide_id,
            status=task.status,
            hold=task.hold,
            html=html,
            reason=task.report.reason if task.report else "",
            rule=task.rule,
            route=task.route,
        )


class RunResponse(BaseModel):
    """One generation of the deck."""

    id: str = Field(description="Run id.")
    status: RunStatus = Field(description="The run goes on only while it is `running`.")
    slides: list[SlideTaskResponse] = Field(description="One entry for each slide of the run.")
    kept: list[str] = Field(description="Slides edited during the run, which were left as is.")
    orchestrating: bool = Field(description="The deck agent answers the reports of the writers.")

    @classmethod
    def from_run(cls, run: Run | None, *, orchestrating: bool = False) -> Self | None:
        if run is None:
            return None
        slides = [SlideTaskResponse.from_task(t) for t in run.slides]
        return cls(
            id=run.id,
            status=run.status,
            slides=slides,
            kept=run.kept,
            orchestrating=orchestrating,
        )


class QuestionItem(BaseModel):
    """A question that waits for the user."""

    id: str = Field(description="Question id.")
    text: str = Field(description="The question.")
    options: list[str] = Field(description="Suggested answers. Any text is accepted.")
    slide_id: str | None = Field(description="The slide that it is about, or null.")

    @classmethod
    def from_question(cls, question: Question) -> Self:
        return cls(
            id=question.id,
            text=question.text,
            options=question.options,
            slide_id=question.slide_id,
        )


class QuestionsResponse(BaseModel):
    """The questions of a project that wait for an answer."""

    questions: list[QuestionItem] = Field(description="The oldest first.")

    @classmethod
    def from_questions(cls, questions: list[Question]) -> Self:
        return cls(questions=[QuestionItem.from_question(q) for q in questions])


class AnswerCreate(BaseModel):
    """Request body to answer one question."""

    model_config = ConfigDict(extra="forbid")

    answer: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=MESSAGE_CHARS.value),
    ] = Field(description="The answer of the user.", examples=["Use the figures of 2025."])
