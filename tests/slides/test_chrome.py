from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from decks.slides.canvas import CANVAS_H, CANVAS_W
from decks.slides.chrome import Chrome
from decks.slides.exceptions import ChromeNotFoundError
from decks.slides.models import SlideHtml
from decks.slides.pages import DeckPages
from decks.slides.render import SlideRenderer

needs_chrome = pytest.mark.skipif(Chrome.find() is None, reason="Chrome is not installed")


async def test_missing_chrome_is_an_error_at_the_first_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(Chrome, "find", staticmethod(lambda: None))
    chrome = Chrome()  # building it must not fail: the chat and the editor do not need Chrome
    with pytest.raises(ChromeNotFoundError):
        await chrome.dump_dom(tmp_path / "page.html")


def test_chrome_path_override_is_used(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake = tmp_path / "chrome"
    fake.write_text("")
    monkeypatch.setenv("CHROME_PATH", str(fake))
    assert Chrome.find() == str(fake)


@needs_chrome
async def test_slide_renders_to_a_canvas_sized_png() -> None:
    slide = SlideHtml(text='<section class="slide"><div class="t">T</div></section>')
    png = await SlideRenderer(Chrome(), DeckPages()).png(slide, "green")
    assert png.startswith(b"\x89PNG")
    with Image.open(BytesIO(png)) as image:
        assert image.size == (CANVAS_W, CANVAS_H)
