import pytest

from decks.slides.chrome import Chrome
from decks.slides.measure import LayoutMeasurer
from decks.slides.models import SlideHtml
from decks.slides.pages import DeckPages

pytestmark = pytest.mark.skipif(Chrome.find() is None, reason="Chrome is not installed")

BOX = 'style="left:64px;top:{top}px;width:{w}px;height:{h}px"'


def slide(body: str) -> SlideHtml:
    frame = '<section class="slide"><div class="t">T</div>{}<div class="take">P</div></section>'
    return SlideHtml(text=frame.format(body))


async def issues(chrome: Chrome, *slides: SlideHtml) -> list[set[str]]:
    found = await LayoutMeasurer(chrome, DeckPages()).measure(list(slides), "green")
    return [{i.code for i in one} for one in found]


async def test_a_clean_slide_has_no_layout_issue(chrome: Chrome) -> None:
    box = BOX.format(top=140, w=300, h=40)
    assert await issues(chrome, slide(f'<div class="abs" {box}>fine</div>')) == [set()]


async def test_text_that_outgrows_its_box_is_reported(chrome: Chrome) -> None:
    long = "word " * 200
    box = BOX.format(top=130, w=300, h=60)
    [found] = await issues(chrome, slide(f'<div class="abs" {box}>{long}</div>'))
    assert "overflow" in found


async def test_content_in_the_takeaway_zone_is_reported(chrome: Chrome) -> None:
    box = BOX.format(top=590, w=300, h=40)
    [found] = await issues(chrome, slide(f'<div class="abs" {box}>low</div>'))
    assert "takeaway-zone" in found


async def test_overlapping_texts_are_reported(chrome: Chrome) -> None:
    a = BOX.format(top=140, w=300, h=40)
    b = BOX.format(top=150, w=300, h=40)
    [found] = await issues(
        chrome, slide(f'<div class="abs" {a}>first</div><div class="abs" {b}>second</div>')
    )
    assert "text-overlap" in found


async def test_the_slides_of_one_page_are_measured_apart(chrome: Chrome) -> None:
    box = BOX.format(top=590, w=300, h=40)
    bad = slide(f'<div class="abs" {box}>low</div>')
    good = slide("")
    first, second = await issues(chrome, good, bad)
    assert first == set()
    assert "takeaway-zone" in second


async def test_a_second_or_nested_slide_element_is_not_counted_as_a_slide(chrome: Chrome) -> None:
    nested = slide('<div class="slide">inner</div>')
    twice = SlideHtml(text=slide("").text * 2)

    box = BOX.format(top=590, w=300, h=40)
    low = slide(f'<div class="abs" {box}>low</div>')

    *_, last = await issues(chrome, nested, twice, low)

    assert "takeaway-zone" in last


def overlay(path: str) -> SlideHtml:
    """A transparent drawing over the whole canvas, as a writer makes one for its arrows."""
    svg = '<svg class="abs" style="left:0;top:0" width="1280" height="720"><path d="{}"/></svg>'
    return slide(svg.format(path))


async def test_a_full_page_drawing_is_judged_by_what_it_draws(chrome: Chrome) -> None:
    clear, low = await issues(chrome, overlay("M100 300 L400 300"), overlay("M100 300 L400 660"))

    assert clear == set()
    assert "takeaway-zone" in low
