from decks.builders.pictures.figure.builder import FigureBuilder
from decks.builders.pictures.figure.spec import FigureSlide
from decks.models.elements import Image, Text


def _spec(**extra: str) -> FigureSlide:
    return FigureSlide(title="T", takeaway="K", image="http://x/y.png", **extra)


def test_figure_picture_spans_the_content_width() -> None:
    images = [e for e in FigureBuilder().build(_spec(caption="c")) if isinstance(e, Image)]

    assert len(images) == 1
    assert (images[0].x, images[0].w, images[0].fit) == (64, 1152, "contain")


def test_figure_has_a_caption_inside_the_body_and_the_source_below_the_banner() -> None:
    elements = FigureBuilder().build(_spec(caption="cap", source="src"))
    picture = next(e for e in elements if isinstance(e, Image))
    texts = {e.text: e for e in elements if isinstance(e, Text)}

    assert set(texts) == {"T", "K", "cap", "Source: src"}
    assert texts["cap"].y >= picture.y + picture.h
    assert texts["Source: src"].y > texts["K"].y
