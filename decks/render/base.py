from abc import ABC, abstractmethod

from decks.builders.charts import ChartRenderer
from decks.models.elements import (
    Chart,
    Element,
    Group,
    Image,
    Line,
    Polygon,
    Shape,
    Table,
    Text,
)
from decks.models.slides import Deck, Slide

from .exceptions import UnsupportedElementError


class DeckRenderer[T](ABC):
    def __init__(self, deck: Deck) -> None:
        self.deck = deck

    @abstractmethod
    def text(self, e: Text) -> T: ...

    @abstractmethod
    def shape(self, e: Shape) -> T: ...

    @abstractmethod
    def line(self, e: Line) -> T: ...

    @abstractmethod
    def polygon(self, e: Polygon) -> T: ...

    @abstractmethod
    def image(self, e: Image) -> T: ...

    @abstractmethod
    def table(self, e: Table) -> T: ...

    @abstractmethod
    def group(self, e: Group, children: list[T]) -> T: ...

    @abstractmethod
    def slide(self, slide: Slide, parts: list[T], number: int) -> T: ...

    def element(self, e: Element) -> T:
        match e:
            case Text():
                return self.text(e)
            case Shape():
                return self.shape(e)
            case Line():
                return self.line(e)
            case Polygon():
                return self.polygon(e)
            case Image():
                return self.image(e)
            case Table():
                return self.table(e)
            case Group():
                return self.group(e, [self.element(child) for child in e.children])
            case Chart():
                return self._chart(e)
            case _:
                raise UnsupportedElementError(type(e).__name__)

    def slides(self) -> list[T]:
        return [
            self.slide(s, [self.element(e) for e in s.elements], number)
            for number, s in enumerate(self.deck.slides, 1)
        ]

    def _chart(self, e: Chart) -> T:
        drawn = ChartRenderer(e.spec).draw(e.x, e.y, e.w, e.h)
        parts = [p.model_copy(update={"id": f"{e.id}.{n}"}) for n, p in enumerate(drawn, 1)]
        group = Group(id=e.id, name="chart", children=parts)
        return self.group(group, [self.element(p) for p in parts])
