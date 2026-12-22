from decks.slides.models import SlideHtml
from decks.slides.pages import DeckPages


def test_the_title_of_a_dark_slide_differs_from_its_background() -> None:
    slide = SlideHtml(text='<section class="slide dark"><div class="t">T</div></section>')

    page = DeckPages().render([slide], "green", title="t")

    assert ".slide.dark{background:var(--primary)" in page
    assert ".slide.dark .t{color:var(--bg)}" in page
