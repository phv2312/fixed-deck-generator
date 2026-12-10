import re

from decks.models.upload import UploadManifest
from decks.repos.base import ModelRepository
from decks.storages.exceptions import ObjectNotFoundError
from decks.storages.interface import FileStorage
from decks.visuals.exceptions import AssetMissingError, AssetPathError
from decks.visuals.models import VisualManifest

ASSET_DIR = "assets"
_ASSET_PATH = re.compile(rf"^{ASSET_DIR}/(?:(v\d+)\.png|(u\d+)\.(?:png|jpg))$")
_UPLOAD_SUFFIX = {"image/png": "png", "image/jpeg": "jpg"}


class AssetRepository:
    def __init__(self, storage: FileStorage) -> None:
        self._storage = storage

    @staticmethod
    def is_asset_path(path: str) -> bool:
        return _ASSET_PATH.match(path) is not None

    async def next_id(self) -> str:
        return f"v{max(await self._numbers('v'), default=0) + 1}"

    async def next_upload_id(self) -> str:
        return f"u{max(await self._numbers('u'), default=0) + 1}"

    def relative_path(self, visual_id: str) -> str:
        return self._key(visual_id, "png")

    async def exists(self, path: str) -> bool:
        match = _ASSET_PATH.match(path)
        if match is None:
            return False
        manifest = self._key(match.group(1) or match.group(2), "json")
        return await self._storage.exists(path) and await self._storage.exists(manifest)

    async def read(self, path: str) -> bytes:
        if not self.is_asset_path(path):
            raise AssetPathError(path)
        if not await self.exists(path):
            raise AssetMissingError(path)
        return await self._storage.read(path)

    async def save(self, manifest: VisualManifest, svg: str, png: bytes) -> None:
        await self._storage.write(
            self._key(manifest.id, "svg"), svg.encode(), content_type="image/svg+xml"
        )
        await self.save_png(manifest, png)

    async def save_png(self, manifest: VisualManifest, png: bytes) -> None:
        await self._storage.write(self._key(manifest.id, "png"), png, content_type="image/png")
        await self._manifest_repository(manifest.id).save(manifest)

    def upload_path(self, upload_id: str, mime: str) -> str:
        return self._key(upload_id, _UPLOAD_SUFFIX[mime])

    async def save_upload(self, manifest: UploadManifest, data: bytes) -> None:
        await self._storage.write(manifest.path, data, content_type=manifest.mime)
        await self._upload_repository(manifest.id).save(manifest)

    async def upload(self, upload_id: str) -> UploadManifest | None:
        return await self._upload_repository(upload_id).load()

    async def uploads(self) -> list[UploadManifest]:
        found = [await self.upload(f"u{n}") for n in sorted(await self._numbers("u"))]
        return [m for m in found if m is not None]

    async def manifest(self, visual_id: str) -> VisualManifest | None:
        return await self._manifest_repository(visual_id).load()

    async def delete(self, visual_id: str) -> None:
        for suffix in ("svg", "png", "json"):
            await self._storage.delete(self._key(visual_id, suffix))

    async def svg(self, visual_id: str) -> str | None:
        try:
            return (await self._storage.read(self._key(visual_id, "svg"))).decode()
        except ObjectNotFoundError:
            return None

    async def manifests(self) -> list[VisualManifest]:
        found = [await self.manifest(f"v{n}") for n in sorted(await self._numbers("v"))]
        return [m for m in found if m is not None]

    async def _numbers(self, letter: str) -> list[int]:
        pattern = re.compile(rf"^{ASSET_DIR}/{letter}(\d+)\.json$")
        return [
            int(match.group(1))
            async for info in self._storage.list_objects(f"{ASSET_DIR}/{letter}")
            if (match := pattern.match(info.key))
        ]

    def _key(self, visual_id: str, suffix: str) -> str:
        return f"{ASSET_DIR}/{visual_id}.{suffix}"

    def _manifest_repository(self, visual_id: str) -> ModelRepository[VisualManifest]:
        return ModelRepository(VisualManifest, self._storage, self._key(visual_id, "json"))

    def _upload_repository(self, upload_id: str) -> ModelRepository[UploadManifest]:
        return ModelRepository(UploadManifest, self._storage, self._key(upload_id, "json"))
