from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class StorageBackend(StrEnum):
    """Targets that a file storage can keep objects in."""

    LOCAL = "local"
    S3 = "s3"


@dataclass(frozen=True, slots=True)
class ObjectInfo:
    """Metadata of one stored object. ``modified_at`` is aware and in UTC."""

    key: str
    size: int
    modified_at: datetime
