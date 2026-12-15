"""Base specs of a slide that tells one point: a title, a takeaway and, for numbers, a source."""

from pydantic import BaseModel, Field

from decks.builders.common import banner, source_line, title_el
from decks.models.base import Text
from decks.models.elements import Element


class FramedSlide(BaseModel):
    """A slide with a title and a takeaway banner. The body is the kind's own."""

    title: str = Field(
        description="Slide headline. State the point of the slide as a short sentence, not a topic."
    )
    takeaway: Text = Field(
        description=(
            "One sentence at the foot of the slide: what the audience should remember from it. "
            "It must follow from the body and name a concrete fact, not repeat the title."
        )
    )

    def frame(self) -> list[Element]:
        """Title and takeaway banner. The kind adds its body between them."""
        return [title_el(self.title), *banner(self.takeaway)]


class SourcedSlide(FramedSlide):
    """A framed slide whose body shows numbers. The source of the numbers is required."""

    source: Text = Field(
        description=(
            "Where the numbers come from, such as 'Load test, 3 nodes, May 2026'. "
            "Write 'Illustrative' when the numbers are an example and not a measurement."
        )
    )

    def frame(self) -> list[Element]:
        return [*super().frame(), source_line(self.source)]
