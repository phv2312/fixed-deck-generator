import json
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from decks import limits
from decks.agents.deck.models import Report, Review
from decks.jobs.exceptions import TaskCycleError
from decks.models.orders import SpawnOrder
from decks.models.plan import Plan, PlannedSlide
from decks.models.slides import Deck, Slide
from decks.models.theme import ThemeName


class HoldCode(StrEnum):
    """Why a task of a run is held. A retry of the run writes the held slides again."""

    PROVIDER = "provider"
    BUDGET = "budget"
    CRASHED = "crashed"
    ERROR = "error"
    REPORT = "report"
    QUESTION = "question"
    STALLED = "stalled"


type RunStatus = Literal["running", "done", "cancelled", "failed"]
type TaskStatus = Literal["queued", "writing", "reviewing", "done", "held"]
type Actor = Literal["writer", "orchestrator", "human", "blocker", "nobody"]

JOBS = "jobs"  # the recipient of the commands
ORCHESTRATOR = "orchestrator"  # the recipient of the reports
ASKED_QUESTION = "Người kiểm tra hỏi về slide {slide_id}: {problem}"


class SlideTask(BaseModel):
    """One slide of a run. ``made`` is kept, so that a restart does not write the slide again."""

    slide_id: str
    made: Slide | None = None
    hold: HoldCode | None = None
    report: Report | None = None
    starts: int = 0  # tries that began and were not stopped cleanly
    instruction: str = ""
    current: str = ""  # the HTML to change, for a rewrite
    messages: list[str] = Field(default_factory=list)  # words of the user, verbatim
    blocked_by: list[str] = Field(default_factory=list)  # slides that must be written first
    rule: str = ""  # the rule that last said whose turn it is
    route: str = ""  # why its writer used the deployment that it used
    round: int = 0  # times it was queued again
    stalls: int = 0
    tokens: int = 0
    refusal: str = ""  # the errors that remained last time
    repeats: int = 0  # times in a row that the same errors remained
    merged: bool = False  # the deck has it
    reviewing: bool = False  # the reviewer looks at a try

    @property
    def status(self) -> TaskStatus:
        if self.hold is not None:
            return "held"
        if self.made is not None:
            return "done"
        if self.reviewing:
            return "reviewing"
        return "writing" if self.starts else "queued"

    @property
    def settled(self) -> bool:
        return self.made is not None or self.hold is not None

    def write_again(self, current: str) -> None:
        """Queue the slide to be changed from ``current``. It keeps its tokens."""
        self.made, self.report, self.merged = None, None, False
        self.current, self.starts = current, 0
        self.round += 1

    @staticmethod
    def heard(old: "SlideTask | None", request: str, *, same_run: bool) -> list[str]:
        """The words of the user for a queued slide. Within one run none of them is lost."""
        if old is None or (request and not same_run):
            return [request] if request else []
        return [*old.messages, *([request] if request and request not in old.messages else [])]

    def requeue(self) -> None:
        self.made, self.hold, self.report, self.merged = None, None, None, False
        self.starts, self.tokens, self.stalls, self.repeats = 0, 0, 0, 0
        self.round += 1


@dataclass(frozen=True)
class TurnRule:
    name: str
    actor: Actor
    matches: Callable[[SlideTask, bool], bool]  # the task, and whether it is blocked


# Whose turn a task is. The first rule that matches wins.
TURN_RULES = (
    TurnRule("asks-the-user", "human", lambda t, _: t.hold is HoldCode.QUESTION),
    TurnRule("held", "orchestrator", lambda t, _: t.hold is not None),
    TurnRule("written", "nobody", lambda t, _: t.made is not None),
    TurnRule("blocked", "blocker", lambda _, blocked: blocked),
    TurnRule("ready", "writer", lambda t, _: True),
)


class Run(BaseModel):
    """One generation or rewrite of slides of the deck of a project."""

    id: str
    project_id: str
    status: RunStatus = "running"
    full: bool = True  # it draws every slide of the plan
    base: Deck | None = None  # the deck at the start, to find the edits made during the run
    theme: ThemeName | None = None  # the theme at the start
    slides: list[SlideTask] = Field(default_factory=list)
    kept: list[str] = Field(default_factory=list)  # slides edited during the run, left as they are
    added: list[str] = Field(default_factory=list)  # plan slides that the run added
    commands: list[str] = Field(default_factory=list)  # keys of the commands that it took
    tokens: int = 0

    @classmethod
    def after(
        cls,
        previous: "Run | None",
        *,
        run_id: str,
        project_id: str,
        base: Deck | None,
        theme: ThemeName,
    ) -> "Run":
        """A new run. It keeps the held slides of the one before, which the deck has."""
        held = [t.model_copy(update={"merged": True}) for t in previous.held] if previous else []
        return cls(
            id=run_id, project_id=project_id, full=False, base=base, theme=theme, slides=held
        )

    @staticmethod
    def state_lines(run: "Run | None", plan: Plan, directives: list[str]) -> dict[str, str]:
        """One line for the deck and one for each plan slide, for the deck agent."""
        writers = run.status if run else "not started"
        lines = {"deck": f"theme {plan.effective_theme}, writers {writers}"}
        # A line of the state: the deck agent gets it once, and again only when it changes.
        if directives:
            lines["directives"] = "for every slide: " + " / ".join(directives)
        for slide in plan.slides:
            task = run.find(slide.id) if run else None
            line = f"{slide.title} - {slide.purpose}"
            if slide.content.image:
                line += f" (image: {slide.content.image})"
            if task is not None:
                line += f" | {task.status}"
                if task.report and task.report.reason:
                    line += f" | {task.report.reason}"
            lines[slide.id] = " ".join(line.split())  # one line for each slide
        return lines

    @property
    def held(self) -> list[SlideTask]:
        return [t for t in self.slides if t.hold is not None]

    def find(self, slide_id: str) -> SlideTask | None:
        return next((t for t in self.slides if t.slide_id == slide_id), None)

    def edited(self, deck: Deck | None, slide_id: str) -> bool:
        """Whether the slide was changed in ``deck`` since the run started from it."""
        before = self.base.slide(slide_id) if self.base else None
        now = deck.slide(slide_id) if deck else None
        return before is not None and now is not None and before.html != now.html

    def rebase(self, deck: Deck | None, slide_ids: list[str]) -> None:
        """Start from these slides as ``deck`` has them now: the work on them takes them over."""
        if deck is None:
            return
        slides = {s.id: s for s in self.base.slides} if self.base else {}
        slides |= {s.id: s for s in deck.slides if s.id in slide_ids}
        self.base = deck.with_slides(list(slides.values()))

    def listeners(self, deck: Deck | None, slide_ids: list[str]) -> tuple[list[str], list[str]]:
        """The slides that words for ``slide_ids`` go to, and those left as the user edited them.

        Without ``slide_ids`` the words are for every slide that is not held. Such words, or words
        that name every slide of the run, leave one that the user changed by hand.
        """
        targets = slide_ids or [t.slide_id for t in self.slides if t.hold is None]
        run_ids = {t.slide_id for t in self.slides}
        every = not slide_ids or (len(run_ids) > 1 and run_ids <= set(slide_ids))
        edited = set(deck.edited_ids) if deck else set()
        by_hand = {
            t.slide_id
            for t in self.slides
            if self.edited(deck, t.slide_id) or (t.merged and t.slide_id in edited)
        }
        left = [i for i in targets if every and i in by_hand]
        return [i for i in targets if i not in left], left

    def html_to_change(self, deck: Deck | None, old: SlideTask | None, slide_id: str) -> str:
        """The HTML that a rewrite changes: the newest of the run, or the hand edit."""
        if old and old.made and not old.merged and not old.hold and not self.edited(deck, slide_id):
            return old.made.html
        shown = deck.slide(slide_id) if deck else None
        return shown.html if shown else ""

    def queue(
        self, slide_id: str, order: SpawnOrder, deck: Deck | None, previous: "Run | None"
    ) -> None:
        """Give the slide to a writer. ``previous`` is the run before, or this one."""
        same_run = previous is self
        old = self.find(slide_id) or (previous.find(slide_id) if previous else None)
        task = SlideTask(
            slide_id=slide_id,
            instruction=order.instruction,
            current="" if order.is_full else self.html_to_change(deck, old, slide_id),
            messages=SlideTask.heard(old, order.request, same_run=same_run),
            blocked_by=old.blocked_by if old and same_run else [],
        )
        if old is not None:
            task.round, task.stalls = old.round + 1, old.stalls
            task.refusal, task.repeats = old.refusal, old.repeats
        self.put(task)

    def put(self, task: SlideTask) -> None:
        """Add the task, or put it in the place of the task of the same slide."""
        old = self.find(task.slide_id)
        if old is None:
            self.slides.append(task)
        else:
            self.slides[self.slides.index(old)] = task

    def link(self, blocker_id: str, slide_id: str) -> bool:
        """Make ``slide_id`` wait for ``blocker_id``. Return whether that is a new link.

        Raise ``TaskCycleError`` when the two would wait for each other.
        """
        task = self.find(slide_id)
        if task is None or blocker_id in task.blocked_by:
            return False
        waits, seen = [blocker_id], set()
        while waits:
            current = waits.pop()
            if current == slide_id:
                raise TaskCycleError(slide_id, blocker_id)
            if current not in seen and (other := self.find(current)) is not None:
                waits += other.blocked_by
            seen.add(current)
        task.blocked_by.append(blocker_id)
        return True

    def link_summary(self, plan: Plan) -> None:
        """Make the closing slide wait for the content slides, to sum them up."""
        if len(plan.slides) < 3 or plan.slides[-1].added:
            return
        for slide in plan.slides[1:-1]:
            self.link(slide.id, plan.slides[-1].id)

    def turn(self, task: SlideTask) -> Actor:
        """Whose turn the task is. The task records the rule that said so."""
        blocked = any((b := self.find(i)) is not None and not b.settled for i in task.blocked_by)
        rule = next(r for r in TURN_RULES if r.matches(task, blocked))
        task.rule = rule.name
        return rule.actor

    def retry(self, deck: Deck) -> None:
        """Queue the held slides again.

        A held slide that was changed by hand, or removed, stays as ``deck`` has it.
        """
        for task in self.slides:
            task.merged = True
            if task.hold is None:
                continue
            shown = deck.slide(task.slide_id)
            html = shown.html if shown else None
            fixed = shown is not None and shown.edited and html != task.current
            if task.made and html != task.made.html:
                task.hold = None
            elif not task.made and fixed:  # nothing was made: the slide of the user takes its place
                task.made, task.hold = shown, None
            else:
                task.requeue()
        self.status, self.base, self.kept, self.tokens = "running", deck, [], 0


class CallTally:
    """How often each tool call of the deck agent failed or worked, to find a loop."""

    def __init__(self) -> None:
        self._counts: Counter[tuple[str, str, bool]] = Counter()

    def note(self, name: str, arguments: str, *, failed: bool) -> str | None:
        """Count the call. Return the report when it just became a loop, else ``None``."""
        try:  # the order of the arguments does not make another call
            arguments = json.dumps(json.loads(arguments), sort_keys=True, ensure_ascii=False)
        except ValueError:
            pass  # arguments that are not JSON are compared as they are
        self._counts[name, arguments, failed] += 1
        cap = limits.FAILED_SAME_CALLS if failed else limits.DONE_SAME_CALLS
        if self._counts[name, arguments, failed] != cap.value:
            return None
        outcome = "failed" if failed else "worked"
        shown = " ".join(arguments.split())[: limits.ERROR_DETAIL_CHARS.value]
        return (
            f"deck needs_orchestrator: the call {name} {shown} {outcome} {cap.value} times; "
            "do not repeat it"
        )


class Command(BaseModel):
    """What the orchestrator or the user asked the writers to do. It is stored before it is done."""

    kind: Literal["spawn", "steer", "close", "cancel"]
    run_id: str = ""  # the run that a spawn starts, when none runs
    order: SpawnOrder = Field(default_factory=SpawnOrder)
    drafts: list[PlannedSlide] = Field(default_factory=list)  # the new plan slides of a spawn
    slide_ids: list[str] = Field(default_factory=list)
    text: str = ""
    restart: bool = False


class Message(BaseModel):
    """One message of the inbox."""

    id: int
    body: str
    key: str


class Question(BaseModel):
    """A question that waits for the user."""

    id: str = Field(default_factory=lambda: uuid4().hex)
    text: str
    options: list[str] = Field(default_factory=list)
    slide_id: str | None = None
    answer: str | None = None

    @classmethod
    def of_review(cls, slide_id: str, review: Review) -> list["Question"]:
        """One question for each finding of the reviewer that only the user can decide."""
        return [
            cls(text=ASKED_QUESTION.format(slide_id=slide_id, problem=f.problem), slide_id=slide_id)
            for f in review.findings
            if f.kind == "ask"
        ]
