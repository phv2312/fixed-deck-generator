import socket
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from threading import Thread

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


@pytest.fixture
def server() -> Iterator[tuple[str, list[str]]]:
    """A local HTTP server: its URL and the paths that were asked for."""
    asked: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            asked.append(self.path)
            self.send_response(204)
            self.end_headers()

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as httpd:
        Thread(target=httpd.serve_forever, daemon=True).start()
        yield f"http://127.0.0.1:{httpd.server_port}", asked
        httpd.shutdown()


@needs_chrome
async def test_the_chrome_flags_reach_no_network(
    server: tuple[str, list[str]], tmp_path: Path
) -> None:
    url, asked = server
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
        udp.bind(("127.0.0.1", 0))
        udp.settimeout(0)  # recv raises at once when nothing arrived
        page = tmp_path / "page.html"  # no policy of the page: the flags alone must hold
        page.write_text(
            f'<img src="{url}/img"><script>const c = new RTCPeerConnection('
            f"{{iceServers: [{{urls: 'stun:127.0.0.1:{udp.getsockname()[1]}'}}]}});"
            "c.createDataChannel('d'); c.createOffer().then(o => c.setLocalDescription(o));"
            "</script>"
        )
        await Chrome().screenshot(page)  # a screenshot waits long enough to send
        assert asked == []
        with pytest.raises(BlockingIOError):
            udp.recv(1)


@needs_chrome
async def test_a_slide_runs_no_script_and_reads_no_file(tmp_path: Path) -> None:
    secret = tmp_path / "secret.html"
    secret.write_text('<body style="background:#f00">')
    slide = SlideHtml(
        text=f'<section class="slide"><iframe src="{secret.as_uri()}" '
        'style="width:1280px;height:720px;border:0"></iframe>'
        f"<script>location.href='{secret.as_uri()}'</script>"
        f'<META http-equiv="refresh" content="0;url={secret.as_uri()}"></section>'
    )
    png = await SlideRenderer(Chrome(), DeckPages()).png(slide, "green")
    with Image.open(BytesIO(png)) as image:
        assert image.convert("RGB").getpixel((600, 400)) != (255, 0, 0)
