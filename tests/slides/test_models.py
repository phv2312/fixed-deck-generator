import pytest

from decks.models.theme import THEMES
from decks.slides.exceptions import SlideParseError
from decks.slides.models import SlideHtml
from decks.slides.pages import DeckPages

SECTION = '<section class="slide"><div class="t">T</div></section>'
PICTURE = '<section class="slide"><img src="assets/v1.png"></section>'


def test_parse_drops_fence_and_prose() -> None:
    reply = f"Here you go:\n```html\n{SECTION}\n```"
    assert SlideHtml.parse(reply).text == SECTION


def test_parse_rejects_a_reply_without_section() -> None:
    with pytest.raises(SlideParseError):
        SlideHtml.parse("sorry, no")


def test_page_number_goes_before_the_closing_tag() -> None:
    assert SlideHtml(text=SECTION).with_page_number(3).endswith('<div class="pn">3</div></section>')


def test_asset_names_lists_project_pictures() -> None:
    assert SlideHtml(text=PICTURE).asset_names == {"v1.png"}


def test_with_images_inlines_known_assets_only() -> None:
    slide = SlideHtml(text=PICTURE.replace("</section>", '<img src="assets/b.png"></section>'))
    shown = slide.with_images({"v1.png": "data:image/png;base64,AA"})
    assert 'src="data:image/png;base64,AA"' in shown.text
    assert 'src="assets/b.png"' in shown.text


def test_page_has_palette_stylesheet_frames_and_numbers() -> None:
    page = DeckPages().render([SlideHtml(text=SECTION)] * 2, "green")
    assert f"--accent:{THEMES['green']['accent']}" in page
    assert ".frame{" in page
    assert page.count('<div class="frame">') == 2
    assert '<div class="pn">2</div>' in page
    assert "<script>" not in page


def test_page_escapes_the_title() -> None:
    page = DeckPages().render([SlideHtml(text=SECTION)], "green", title="<b>x</b>")
    assert "<title>&lt;b&gt;x&lt;/b&gt;</title>" in page


def test_page_inlines_images_and_runs_the_script() -> None:
    page = DeckPages().render(
        [SlideHtml(text=PICTURE)], "orange", script="run()", images={"v1.png": "data:image/png;x"}
    )
    assert 'src="data:image/png;x"' in page
    assert "run()" in page


def test_data_uris_go_back_to_asset_names() -> None:
    slide = SlideHtml(text='<section class="slide"><img src="assets/u1.png"></section>')
    shown = slide.with_images({"u1.png": "data:image/png;base64,AA//AA"})

    assert shown.text != slide.text
    assert shown.with_asset_names({"u1.png": "data:image/png;base64,AA//AA"}) == slide


def test_a_single_quoted_asset_source_is_a_picture() -> None:
    assert SlideHtml(text="<img src='assets/u2.jpg'>").asset_names == {"u2.jpg"}


def test_a_page_cannot_send_a_form_or_change_its_base() -> None:
    page = DeckPages().render([SlideHtml(text=SECTION)], "green")

    assert "form-action 'none'; base-uri 'none'" in page
