from typing import Self

from pydantic import BaseModel, Field

from decks.models.theme import ThemeName


class Slide(BaseModel):
    """One slide: its id and the ``<section class="slide">`` element that draws it."""

    id: str
    html: str = Field(description="The HTML of the slide, from <section> to </section>.")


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
        """The slides of ``current`` that changed after ``base`` and differ from this deck."""
        before = {s.id: s.html for s in base.slides} if base else {}
        made = {s.id: s.html for s in self.slides}
        return [s.id for s in current.slides if s.html not in (before.get(s.id), made.get(s.id))]

    def keeping(self, current: Self, ids: list[str], order: list[str]) -> Self:
        """This deck with the slides ``ids`` of ``current``, in ``order``, on its revision."""
        by_id = {s.id: s for s in self.slides} | {s.id: s for s in current.slides if s.id in ids}
        slides = [by_id[i] for i in order if i in by_id]
        return self.model_copy(update={"revision": current.revision, "slides": slides})

    def with_slides_inserted(self, new: list[Slide], position: int) -> Self:
        """Insert ``new`` at the index ``position``. ``position_after`` gives that index."""
        return self.with_slides([*self.slides[:position], *new, *self.slides[position:]])
