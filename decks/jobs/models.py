from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

from decks.agents.deck.models import MadeSlide
from decks.models.slides import Deck

type RunStatus = Literal["running", "done", "cancelled", "failed"]
type TaskStatus = Literal["queued", "writing", "done", "held"]


class HoldCode(StrEnum):
    """Why a slide is held. A retry of the run writes the held slides again."""

    PROVIDER = "provider"
    BUDGET = "budget"
    CRASHED = "crashed"
    ERROR = "error"


class SlideTask(BaseModel):
    """One slide of a run. ``made`` is kept, so that a restart does not write the slide again."""

    slide_id: str
    made: MadeSlide | None = None
    hold: HoldCode | None = None
    starts: int = 0  # tries that began and were not stopped cleanly

    @property
    def status(self) -> TaskStatus:
        if self.hold is not None:
            return "held"
        if self.made is not None:
            return "done"
        return "writing" if self.starts else "queued"


class Run(BaseModel):
    """One generation of the deck of a project."""

    id: str
    project_id: str
    status: RunStatus = "running"
    base: Deck | None = None  # the deck at the start, to find the edits made during the run
    slides: list[SlideTask] = Field(default_factory=list)
    kept: list[str] = Field(default_factory=list)  # slides edited during the run, left as they are

    def task(self, slide_id: str) -> SlideTask:
        """The task of the slide. A slide that the plan got after the start gets a new one."""
        task = next((t for t in self.slides if t.slide_id == slide_id), None)
        if task is None:
            task = SlideTask(slide_id=slide_id)
            self.slides.append(task)
        return task

    @property
    def held(self) -> list[SlideTask]:
        return [t for t in self.slides if t.hold is not None]

    def retry(self, deck: Deck) -> None:
        """Queue the slides that still show the plain slide of a hold.

        The other slides stay as ``deck`` has them: also a held slide that was changed by hand,
        and a slide that was added after the run.
        """
        tasks = {t.slide_id: t for t in self.slides}
        self.slides = []
        for slide in deck.slides:
            task = tasks.get(slide.id) or SlideTask(slide_id=slide.id)
            if task.hold and task.made and task.made.slide.html == slide.html:
                task.made, task.starts = None, 0
            else:
                task.made = MadeSlide(slide=slide)
            task.hold = None
            self.slides.append(task)
        self.status, self.base, self.kept = "running", deck, []
