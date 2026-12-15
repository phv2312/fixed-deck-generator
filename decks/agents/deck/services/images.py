import base64
from collections.abc import Iterable
from typing import ClassVar

from decks.repos.assets import ASSET_DIR, AssetRepository
from decks.repos.exceptions import AssetMissingError, AssetPathError


class SlideImages:
    """The uploaded pictures that a slide shows, as data URIs for a page that Chrome loads."""

    MIME: ClassVar[dict[str, str]] = {"png": "image/png", "jpg": "image/jpeg"}

    def __init__(self, assets: AssetRepository) -> None:
        self._assets = assets

    async def uris(self, names: Iterable[str]) -> dict[str, str]:
        """The data URI of each picture file name. A picture that is gone is left out."""
        found: dict[str, str] = {}
        for name in sorted(set(names)):
            try:
                data = await self._assets.read(f"{ASSET_DIR}/{name}")
            except (AssetMissingError, AssetPathError):
                continue
            mime = self.MIME[name.rsplit(".", 1)[-1]]
            found[name] = f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"
        return found
