from pathlib import Path

import pytest
from pydantic_ai.workspaces import LocalWorkspaceBackend, Workspace

from decks.slides.chrome import Chrome
from decks.slides.exceptions import SlideParseError
from decks.slides.measure import LayoutMeasurer
from decks.slides.models import SlideHtml
from decks.slides.pages import DeckPages

FRAME = '<section class="slide"><div class="t">T</div>{}<div class="take">P</div></section>'
BOX = '<div class="abs" style="left:64px;top:{top}px;width:300px;height:40px">text</div>'


def test_a_reply_becomes_one_section() -> None:
    section = FRAME.format("")
    assert SlideHtml.parse(f"Here:\n```html\n{section}\n```").text == section
    with pytest.raises(SlideParseError):
        SlideHtml.parse("sorry, no")


@pytest.mark.skipif(Chrome.find() is None, reason="Chrome is not installed")
async def test_the_layout_check_finds_a_broken_slide(tmp_path: Path) -> None:
    chrome = Chrome(Workspace(LocalWorkspaceBackend(tmp_path)))
    slides = [SlideHtml(text=FRAME.format(BOX.format(top=top))) for top in (140, 590)]

    clean, low = await LayoutMeasurer(chrome, DeckPages()).measure(slides, "green")

    assert clean == []
    assert "takeaway-zone" in {issue.code for issue in low}
