from typing import cast

import pytest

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
from decks.models.theme import FONT, THEMES
from decks.render.base import DeckRenderer
from decks.render.exceptions import UnsupportedElementError


class RecordingRenderer(DeckRenderer[str]):
    def text(self, e: Text) -> str:
        return "text"

    def shape(self, e: Shape) -> str:
        return "shape"

    def line(self, e: Line) -> str:
        return "line"

    def polygon(self, e: Polygon) -> str:
        return "polygon"

    def image(self, e: Image) -> str:
        return "image"

    def table(self, e: Table) -> str:
        return "table"

    def group(self, e: Group, children: list[str]) -> str:
        return f"group({','.join(children)})"

    def slide(self, slide: Slide, parts: list[str], number: int) -> str:
        return f"{number}:{'+'.join(parts)}"


def make_deck(*slides: Slide) -> Deck:
    return Deck(revision=1, theme="green", palette=THEMES["green"], font=FONT, slides=list(slides))


BOX = {"x": 0, "y": 0, "w": 10, "h": 10}


@pytest.mark.parametrize(
    ("element", "expected"),
    [
        (Text(text="a", **BOX), "text"),
        (Shape(**BOX), "shape"),
        (Line(x1=0, y1=0, x2=1, y2=1), "line"),
        (Polygon(points=[(0, 0), (1, 1), (0, 1)]), "polygon"),
        (Image(src="a.png", **BOX), "image"),
        (Table(rows=[["a"]], **BOX), "table"),
        (Group(children=[Shape(**BOX), Text(text="a", **BOX)]), "group(shape,text)"),
    ],
)
def test_element_goes_to_the_method_of_its_type(element: Element, expected: str) -> None:
    assert RecordingRenderer(make_deck()).element(element) == expected


def test_chart_is_drawn_into_a_group_with_stable_ids() -> None:
    groups: list[Group] = []

    class Spy(RecordingRenderer):
        def group(self, e: Group, children: list[str]) -> str:
            groups.append(e)
            return super().group(e, children)

    Spy(make_deck()).element(Chart(id="c1", **BOX))
    Spy(make_deck()).element(Chart(id="c1", **BOX))

    first, second = groups
    assert (first.id, first.name) == ("c1", "chart")
    assert [c.id for c in first.children] == [c.id for c in second.children]
    assert first.children[0].id == "c1.1"


def test_unknown_element_raises_unsupported_element_error() -> None:
    renderer = RecordingRenderer(make_deck())

    with pytest.raises(UnsupportedElementError, match="unsupported element type: object"):
        renderer.element(cast(Element, object()))


def test_slides_number_from_one_and_keep_the_order() -> None:
    first = Slide(id="a", family="body", kind="content", elements=[Shape(**BOX)])
    second = Slide(id="b", family="body", kind="content", elements=[Text(text="a", **BOX)])

    assert RecordingRenderer(make_deck(first, second)).slides() == ["1:shape", "2:text"]
