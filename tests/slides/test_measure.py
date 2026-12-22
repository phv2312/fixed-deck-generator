from unittest.mock import AsyncMock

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


async def issues(*slides: SlideHtml) -> list[set[str]]:
    found = await LayoutMeasurer(Chrome(), DeckPages()).measure(list(slides), "green")
    return [{i.code for i in one} for one in found]


async def test_a_clean_slide_has_no_layout_issue() -> None:
    box = BOX.format(top=140, w=300, h=40)
    assert await issues(slide(f'<div class="abs" {box}>fine</div>')) == [set()]


async def test_text_that_outgrows_its_box_is_reported() -> None:
    long = "word " * 200
    box = BOX.format(top=130, w=300, h=60)
    [found] = await issues(slide(f'<div class="abs" {box}>{long}</div>'))
    assert "overflow" in found


async def test_content_in_the_takeaway_zone_is_reported() -> None:
    box = BOX.format(top=590, w=300, h=40)
    [found] = await issues(slide(f'<div class="abs" {box}>low</div>'))
    assert "takeaway-zone" in found


async def test_overlapping_texts_are_reported() -> None:
    a = BOX.format(top=140, w=300, h=40)
    b = BOX.format(top=150, w=300, h=40)
    [found] = await issues(
        slide(f'<div class="abs" {a}>first</div><div class="abs" {b}>second</div>')
    )
    assert "text-overlap" in found


async def test_the_slides_of_one_page_are_measured_apart() -> None:
    box = BOX.format(top=590, w=300, h=40)
    bad = slide(f'<div class="abs" {box}>low</div>')
    good = slide("")
    first, second = await issues(good, bad)
    assert first == set()
    assert "takeaway-zone" in second


async def test_a_second_or_nested_slide_element_is_not_counted_as_a_slide() -> None:
    nested = slide('<div class="slide">inner</div>')
    twice = SlideHtml(text=slide("").text * 2)

    box = BOX.format(top=590, w=300, h=40)
    low = slide(f'<div class="abs" {box}>low</div>')

    *_, last = await issues(nested, twice, low)

    assert "takeaway-zone" in last


def overlay(path: str) -> SlideHtml:
    """A transparent drawing over the whole canvas, as a writer makes one for its arrows."""
    svg = '<svg class="abs" style="left:0;top:0" width="1280" height="720"><path d="{}"/></svg>'
    return slide(svg.format(path))


async def test_a_full_page_drawing_is_judged_by_what_it_draws() -> None:
    clear, low = await issues(overlay("M100 300 L400 300"), overlay("M100 300 L400 660"))

    assert clear == set()
    assert "takeaway-zone" in low


async def test_the_same_page_is_laid_out_once() -> None:
    chrome = Chrome()
    dump = AsyncMock(wraps=chrome.dump_dom)
    chrome.dump_dom = dump
    measurer = LayoutMeasurer(chrome, DeckPages())
    low = slide(f'<div class="abs" {BOX.format(top=590, w=300, h=40)}>low</div>')

    first = await measurer.measure([low], "green")
    first[0].clear()  # what a caller does with its result stays its own
    again = await measurer.measure([low], "green")
    await measurer.measure([low], "orange")

    assert "takeaway-zone" in {i.code for i in again[0]}
    assert dump.await_count == 2


def drawing(shape: str) -> SlideHtml:
    """A drawing that ends at y=500 and clips what goes beyond it."""
    svg = '<svg class="abs" style="left:0;top:0" width="1280" height="500">{}</svg>'
    return slide(svg.format(shape))


async def test_what_a_drawing_clips_is_not_drawn() -> None:
    assert await issues(drawing('<path d="M100 300 L100 700"/>')) == [set()]


async def test_the_stroke_and_the_html_of_a_drawing_are_drawn() -> None:
    ring = '<circle cx="300" cy="500" r="110" fill="none" stroke="black" stroke-width="80"/>'
    label = '<foreignObject y="630" width="200" height="60"><div>low</div></foreignObject>'
    full = '<svg class="abs" style="left:0;top:0" width="1280" height="720">{}</svg>'

    found = await issues(slide(full.format(ring)), slide(full.format(label)))

    assert all("takeaway-zone" in one for one in found)
