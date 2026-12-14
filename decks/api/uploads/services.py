import asyncio
import warnings
from io import BytesIO
from pathlib import PurePosixPath

from PIL import Image, ImageOps

from decks.agents.upload.services import ImageDescriber
from decks.agents.usage import UsageMeter
from decks.api.uploads.exceptions import (
    UnsupportedMediaError,
    UploadLimitError,
    UploadNotFoundError,
    UploadTooLargeError,
)
from decks.api.uploads.models import Picture, UploadLimits
from decks.models.upload import UploadManifest
from decks.repos import ProjectRepositories, Repos

MAX_PIXELS = 40_000_000  # checked from the header, before the pixels are decoded
MAX_SIDE = 1920  # longest side of a stored picture
ACCEPTED_FORMATS = ("PNG", "JPEG", "WEBP")
JPEG_FORMATS = ("JPEG", "MPO")  # a phone photo can report MPO
JPEG_QUALITY = 88


class PictureNormalizer:
    """Rewrite a picture: upright, without metadata, and not larger than a slide needs."""

    def normalize(self, data: bytes) -> Picture:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                return self._rewrite(data)
        except (
            OSError,
            SyntaxError,
            ValueError,
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
        ) as error:
            raise UnsupportedMediaError(MAX_PIXELS) from error

    def _rewrite(self, data: bytes) -> Picture:
        with Image.open(BytesIO(data), formats=ACCEPTED_FORMATS) as source:
            if source.width * source.height > MAX_PIXELS:
                raise UnsupportedMediaError(MAX_PIXELS)
            jpeg = source.format in JPEG_FORMATS
            upright = ImageOps.exif_transpose(source)
            picture = upright.convert("RGB" if jpeg else "RGBA")
        picture.thumbnail((MAX_SIDE, MAX_SIDE))
        picture.info.clear()  # Pillow writes EXIF and colour profiles back from `info`
        out = BytesIO()
        if jpeg:
            picture.save(out, "JPEG", quality=JPEG_QUALITY)
        else:
            picture.save(out, "PNG", optimize=True)
        mime = "image/jpeg" if jpeg else "image/png"
        return Picture(out.getvalue(), mime, picture.width, picture.height)


# The caller of `add` must hold the write lock of the project.
class UploadService:
    def __init__(
        self,
        repositories: ProjectRepositories,
        describer: ImageDescriber,
        limits: UploadLimits,
        *,
        normalizer: PictureNormalizer | None = None,
    ) -> None:
        self._repositories = repositories
        self._describer = describer
        self._limits = limits
        self._normalizer = normalizer or PictureNormalizer()

    @property
    def max_bytes(self) -> int:
        return self._limits.max_bytes

    async def add(self, project_id: str, filename: str, data: bytes) -> UploadManifest:
        repos = await self._repositories.for_project(project_id)
        if len(data) > self._limits.max_bytes:
            raise UploadTooLargeError(self._limits.max_bytes)
        if len(await repos.assets.uploads()) >= self._limits.max_count:
            raise UploadLimitError(self._limits.max_count)
        picture = await asyncio.to_thread(self._normalizer.normalize, data)
        name = PurePosixPath(filename.replace("\\", "/")).name or "picture"
        alt = await self._describe(repos, picture)
        upload_id = await repos.assets.next_upload_id()
        manifest = UploadManifest(
            id=upload_id,
            path=repos.assets.upload_path(upload_id, picture.mime),
            alt=alt or name,
            name=name,
            mime=picture.mime,
            width=picture.width,
            height=picture.height,
        )
        await repos.assets.save_upload(manifest, picture.data)
        return manifest

    async def _describe(self, repos: Repos, picture: Picture) -> str | None:
        """Describe the picture. A project without tokens left gets the file name instead."""
        if (await repos.usage.get()).exceeded:
            return None
        meter = UsageMeter()
        try:
            return await self._describer.describe(picture.data, picture.mime, meter)
        finally:
            await repos.usage.record(meter.total)

    async def pictures(self, project_id: str) -> list[UploadManifest]:
        repos = await self._repositories.for_project(project_id)
        return await repos.assets.uploads()

    async def content(self, project_id: str, upload_id: str) -> Picture:
        repos = await self._repositories.for_project(project_id)
        manifest = await repos.assets.upload(upload_id)
        if manifest is None:
            raise UploadNotFoundError(project_id, upload_id)
        data = await repos.assets.read(manifest.path)
        return Picture(data, manifest.mime, manifest.width, manifest.height)
