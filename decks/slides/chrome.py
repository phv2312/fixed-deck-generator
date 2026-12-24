import asyncio
import io
import os
import shutil
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

import anyio
from PIL import Image
from pydantic_ai.workspaces import CommandResult, Workspace, WorkspaceTimeoutError

from decks import limits
from decks.slides.canvas import CANVAS_H, CANVAS_W
from decks.slides.exceptions import ChromeFailedError, ChromeNotFoundError

CHROME_CANDIDATES = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
)
CHROME_ENV = "CHROME_PATH"  # set it to use a Chrome that is not on the usual paths

PAGE_FILE = "page.html"
SHOT_FILE = "shot.png"


class Chrome:
    """Headless Chrome: load a page, then read its DOM or take a screenshot of it.

    It runs in ``workspace``: a folder of this machine, which isolates nothing, or a container.
    """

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
        workspace: Workspace,
        *,
        executable: str | None = None,
        timeout: float = limits.CHROME_SECONDS.value,
        concurrency: int = limits.CHROME_PROCESSES.value,
    ) -> None:
        self._workspace = workspace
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

    async def dump_dom(self, page: str) -> str:
        """The DOM of the HTML ``page`` after its scripts ran."""
        async with self._folder(page) as folder:
            result = await self._run(
                folder, self.MEASURE_WINDOW, "--virtual-time-budget=2000", "--dump-dom"
            )
        return result.stdout

    async def screenshot(self, page: str) -> bytes:
        """A PNG of the top-left 1280 x 720 of the HTML ``page``."""
        async with self._folder(page) as folder:
            size = f"--window-size={CANVAS_W},{CANVAS_H + self.CHROME_BAR}"
            result = await self._run(folder, size, f"--screenshot={folder}/{SHOT_FILE}")
            try:
                shot = await self._workspace.read_bytes(f"{folder}/{SHOT_FILE}")
            except FileNotFoundError as error:
                raise ChromeFailedError(detail=result.stderr[-300:] or "no screenshot") from error
        out = io.BytesIO()
        with Image.open(io.BytesIO(shot)) as image:
            image.crop((0, 0, CANVAS_W, CANVAS_H)).save(out, format="PNG")
        return out.getvalue()

    @asynccontextmanager
    async def _folder(self, page: str) -> AsyncGenerator[str]:
        """The absolute path of a new folder of the workspace that holds ``page``."""
        folder = await self._workspace.resolve(uuid4().hex)
        try:
            await self._workspace.write_text(f"{folder}/{PAGE_FILE}", page)
            yield folder
        finally:
            with anyio.CancelScope(shield=True):  # a cancelled caller must not leave the files
                if await self._workspace.exists(folder):
                    await self._workspace.remove(folder)

    def _resolve(self) -> str:
        if self._executable is None:
            self._executable = self.find()
        if self._executable is None:
            raise ChromeNotFoundError
        return self._executable

    async def _run(self, folder: str, *args: str) -> CommandResult:
        url = f"file://{quote(folder)}/{PAGE_FILE}"
        command = [self._resolve(), *self.FLAGS, *args, url]
        async with self._gate:
            try:
                # The workspace stops Chrome and its children, also when the caller is cancelled.
                return await self._workspace.run(command, timeout=self._timeout)
            except WorkspaceTimeoutError as error:
                raise ChromeFailedError(detail=f"timeout after {self._timeout:g}s") from error
