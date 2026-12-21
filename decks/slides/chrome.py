import asyncio
import io
import os
import shutil
import tempfile
from pathlib import Path

from PIL import Image

from decks import limits
from decks.slides.canvas import CANVAS_H, CANVAS_W
from decks.slides.exceptions import ChromeFailedError, ChromeNotFoundError

CHROME_CANDIDATES = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
)
CHROME_ENV = "CHROME_PATH"  # set it to use a Chrome that is not on the usual paths


class Chrome:
    """Headless Chrome: load a local page, then read its DOM or take a screenshot of it."""

    CHROME_BAR = 160  # headless Chrome gives the page a shorter viewport than the window
    MEASURE_WINDOW = "--window-size=1400,900"
    # The page holds HTML that a model wrote: no host resolves, so it reaches no network.
    FLAGS = (
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--host-resolver-rules=MAP * ~NOTFOUND",
        "--webrtc-ip-handling-policy=disable_non_proxied_udp",  # WebRTC needs no host name
    )

    def __init__(
        self,
        *,
        executable: str | None = None,
        timeout: float = limits.CHROME_SECONDS.value,
        concurrency: int = limits.CHROME_PROCESSES.value,
    ) -> None:
        self._executable = executable  # looked up at the first run, so a missing Chrome fails there
        self._timeout = timeout
        self._gate = asyncio.Semaphore(concurrency)

    @staticmethod
    def find() -> str | None:
        """The path of Chrome or Chromium on this machine, or None."""
        override = os.environ.get(CHROME_ENV)
        if override and Path(override).is_file():
            return override
        for name in ("google-chrome", "chromium", "chromium-browser"):
            found = shutil.which(name)
            if found:
                return found
        return next((c for c in CHROME_CANDIDATES if Path(c).is_file()), None)

    async def dump_dom(self, page_path: Path) -> str:
        """The DOM of the page after its scripts ran."""
        out, _ = await self._run(
            self.MEASURE_WINDOW, "--virtual-time-budget=2000", "--dump-dom", page_path.as_uri()
        )
        return out

    async def screenshot(self, page_path: Path) -> bytes:
        """A PNG of the top-left 1280 x 720 of the page."""
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "shot.png"
            size = f"--window-size={CANVAS_W},{CANVAS_H + self.CHROME_BAR}"
            _, err = await self._run(size, f"--screenshot={target}", page_path.as_uri())
            if not target.exists():
                raise ChromeFailedError(detail=err[-300:] or "no screenshot")
            out = io.BytesIO()
            with Image.open(target) as shot:
                shot.crop((0, 0, CANVAS_W, CANVAS_H)).save(out, format="PNG")
            return out.getvalue()

    def _resolve(self) -> str:
        if self._executable is None:
            self._executable = self.find()
        if self._executable is None:
            raise ChromeNotFoundError
        return self._executable

    async def _run(self, *args: str) -> tuple[str, str]:
        executable = self._resolve()
        async with self._gate:
            process = await asyncio.create_subprocess_exec(
                executable,
                *self.FLAGS,
                *args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                out, err = await asyncio.wait_for(process.communicate(), self._timeout)
            except TimeoutError as error:
                process.kill()
                await process.wait()
                raise ChromeFailedError(detail=f"timeout after {self._timeout:g}s") from error
            except asyncio.CancelledError:
                process.kill()  # a cancelled caller must not leave a Chrome running
                raise
        return out.decode("utf-8", "replace"), err.decode("utf-8", "replace")
