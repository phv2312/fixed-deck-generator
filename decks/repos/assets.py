import re

from decks.models.upload import UploadManifest
from decks.repos.base import ModelRepository
from decks.repos.exceptions import AssetMissingError, AssetPathError
from decks.storages.interface import FileStorage

ASSET_DIR = "assets"
_ASSET_PATH = re.compile(rf"^{ASSET_DIR}/(u\d+)\.(?:png|jpg)$")
_UPLOAD_SUFFIX = {"image/png": "png", "image/jpeg": "jpg"}


class AssetRepository:
    """The pictures that the user uploaded: ``assets/u<n>.png|jpg`` and its ``u<n>.json``."""

    def __init__(self, storage: FileStorage) -> None:
        self._storage = storage

    @staticmethod
    def is_asset_path(path: str) -> bool:
        return _ASSET_PATH.match(path) is not None

    async def next_upload_id(self) -> str:
        return f"u{max(await self._numbers(), default=0) + 1}"

    async def exists(self, path: str) -> bool:
        match = _ASSET_PATH.match(path)
        if match is None:
            return False
        return await self._storage.exists(path) and await self._storage.exists(
            self._key(match.group(1), "json")
        )

    async def read(self, path: str) -> bytes:
        if not self.is_asset_path(path):
            raise AssetPathError(path)
        if not await self.exists(path):
            raise AssetMissingError(path)
        return await self._storage.read(path)

    def upload_path(self, upload_id: str, mime: str) -> str:
        return self._key(upload_id, _UPLOAD_SUFFIX[mime])

    async def save_upload(self, manifest: UploadManifest, data: bytes) -> None:
        await self._storage.write(manifest.path, data, content_type=manifest.mime)
        await self._upload_repository(manifest.id).save(manifest)

    async def upload(self, upload_id: str) -> UploadManifest | None:
        return await self._upload_repository(upload_id).load()

    async def uploads(self) -> list[UploadManifest]:
        found = [await self.upload(f"u{n}") for n in sorted(await self._numbers())]
        return [m for m in found if m is not None]

    async def _numbers(self) -> list[int]:
        pattern = re.compile(rf"^{ASSET_DIR}/u(\d+)\.json$")
        return [
            int(match.group(1))
            async for info in self._storage.list_objects(f"{ASSET_DIR}/u")
            if (match := pattern.match(info.key))
        ]

    def _key(self, upload_id: str, suffix: str) -> str:
        return f"{ASSET_DIR}/{upload_id}.{suffix}"

    def _upload_repository(self, upload_id: str) -> ModelRepository[UploadManifest]:
        return ModelRepository(UploadManifest, self._storage, self._key(upload_id, "json"))
