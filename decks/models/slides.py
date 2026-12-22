from typing import Self

from pydantic import BaseModel, Field

from decks.models.theme import ThemeName


class Slide(BaseModel):
    """One slide: its id and the ``<section class="slide">`` element that draws it."""

    id: str
    html: str = Field(description="The HTML of the slide, from <section> to </section>.")
    edited: bool = False  # by the user, by hand: a rebuild of the deck leaves it as it is


class Deck(BaseModel):
    """The deck of a project (deck.json): the theme and the HTML of each slide."""

    revision: int = 0
    theme: ThemeName
    slides: list[Slide]

    def index_of(self, slide_id: str) -> int | None:
        return next((i for i, s in enumerate(self.slides) if s.id == slide_id), None)

    def slide(self, slide_id: str) -> Slide | None:
        index = self.index_of(slide_id)
        return None if index is None else self.slides[index]

    @property
    def edited_ids(self) -> list[str]:
        """The slides that the user changed by hand."""
        return [s.id for s in self.slides if s.edited]

    def position_after(self, after_id: str | None) -> int | None:
        """The index for a new slide after ``after_id``, or at the end when it is ``None``.

        Return ``None`` when the deck has no slide ``after_id``.
        """
        if after_id is None:
            return len(self.slides)
        index = self.index_of(after_id)
        return None if index is None else index + 1

    def with_slide(self, index: int, slide: Slide) -> Self:
        slides = list(self.slides)
        slides[index] = slide
        return self.model_copy(update={"slides": slides})

    def with_slides(self, slides: list[Slide]) -> Self:
        return self.model_copy(update={"slides": slides})

    def edited_in(self, current: Self, base: Self | None) -> list[str]:
        """The slides of this deck that ``current`` changed after ``base``."""
        before = {s.id: s.html for s in base.slides} if base else {}
        made = {s.id: s.html for s in self.slides}
        return [
            s.id
            for s in current.slides
            if s.id in made and s.html not in (before.get(s.id), made[s.id])
        ]

    def keeping(self, current: Self, ids: list[str], order: list[str]) -> Self:
        """``current`` with the slides of this deck, but its own ``ids``, in ``order``."""
        by_id = {s.id: s for s in current.slides}
        edited = set(current.edited_ids)  # a new version of a slide still holds that work
        by_id |= {
            s.id: s.model_copy(update={"edited": s.id in edited})
            for s in self.slides
            if s.id not in ids
        }
        slides = [by_id[i] for i in order if i in by_id]
        return self.model_copy(update={"revision": current.revision, "slides": slides})
