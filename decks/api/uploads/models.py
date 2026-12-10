from dataclasses import dataclass

from decks.models.upload import UploadMime


@dataclass(frozen=True)
class Picture:
    data: bytes
    mime: UploadMime
    width: int
    height: int


@dataclass(frozen=True)
class UploadLimits:
    max_bytes: int
    max_count: int
