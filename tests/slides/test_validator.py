import pytest

from decks.slides.models import SlideHtml
from decks.slides.validator import SlideValidator

GOOD = (
    '<section class="slide"><div class="t">Title</div>'
    '<div class="abs" style="left:64px;top:120px;width:400px;height:100px">Body</div>'
    '<div class="take">Point</div></section>'
)


def codes(html: str) -> set[str]:
    return {issue.code for issue in SlideValidator().check(SlideHtml(text=html))}


def test_good_slide_has_no_issue() -> None:
    assert codes(GOOD) == set()


@pytest.mark.parametrize(
    ("snippet", "code"),
    [
        ('<div style="color:#ff0000">x</div>', "color-literal"),
        ('<svg><rect fill="rgb(1,2,3)"/></svg>', "color-literal"),
        ("<script>alert(1)</script>", "forbidden-tag"),
        ('<div onclick="x()">x</div>', "event-attribute"),
        ('<svg width="10"><text x="1">label</text></svg>', "svg-text"),
        ('<img src="https://example.com/a.png">', "forbidden-tag"),
        ('<div style="font-size:9px">x</div>', "font-too-small"),
        (
            '<div class="abs" style="left:1200px;top:100px;width:200px;height:50px">x</div>',
            "out-of-canvas",
        ),
        (
            '<div class="abs" style="left:64px;top:600px;width:200px;height:200px">x</div>',
            "out-of-canvas",
        ),
        ('<a href="https://example.com">x</a>', "external-url"),
        ('<svg><path d="M0 0H9 M20 0H29" marker-end="url(#a)"/></svg>', "marker-on-subpaths"),
    ],
)
def test_each_rule_is_reported(snippet: str, code: str) -> None:
    html = GOOD.replace("Body", snippet)
    assert code in codes(html)


def test_framed_slide_needs_title_and_takeaway() -> None:
    found = codes('<section class="slide"><div>x</div></section>')
    assert {"no-title", "no-takeaway"} <= found


def test_cover_has_no_takeaway() -> None:
    assert codes('<section class="slide tint"><div class="take">x</div></section>') == {
        "takeaway-on-cover"
    }


def test_one_arrow_per_path_is_fine() -> None:
    html = GOOD.replace("Body", '<svg><path d="M0 0H9 V20" marker-end="url(#a)"/></svg>')
    assert "marker-on-subpaths" not in codes(html)


def test_a_marker_reference_is_not_a_color() -> None:
    ref = '<svg><path d="M0 0 L9 9" marker-end="url(#add)"/></svg>'
    slide = SlideHtml(text=GOOD.replace("Body", ref))

    assert SlideValidator().check(slide) == []


def test_a_broken_number_is_not_a_crash() -> None:
    slide = SlideHtml(text=GOOD.replace('class="t"', 'class="t" style="font-size:1.5.2px"'))

    assert isinstance(SlideValidator().check(slide), list)
