from dataclasses import dataclass
from http import HTTPStatus

from decks.exceptions import AppError


@dataclass(eq=False)
class StorageError(AppError):
    """Base class of storage errors."""

    TEMPLATE = "storage error"


@dataclass(eq=False)
class InvalidObjectKeyError(StorageError):
    """Raised when a key or a prefix breaks the key rules."""

    TEMPLATE = "invalid object key: {key!r}"
    key: str


@dataclass(eq=False)
class ObjectNotFoundError(StorageError):
    """Raised when no object exists under the key."""

    TEMPLATE = "object not found: {key}"
    STATUS_CODE = HTTPStatus.NOT_FOUND
    key: str


@dataclass(eq=False)
class StorageUnavailableError(StorageError):
    """Raised on an I/O, network, or permission failure of a backend."""

    TEMPLATE = "storage {backend} failed on {key}: {reason}"
    STATUS_CODE = HTTPStatus.SERVICE_UNAVAILABLE
    backend: str
    key: str
    reason: str
