from dataclasses import dataclass
from http import HTTPStatus

from decks.exceptions import AppError


@dataclass(eq=False)
class StorageError(AppError):
    TEMPLATE = "storage error"


@dataclass(eq=False)
class InvalidObjectKeyError(StorageError):
    TEMPLATE = "invalid object key: {key!r}"
    key: str


@dataclass(eq=False)
class ObjectNotFoundError(StorageError):
    TEMPLATE = "object not found: {key}"
    STATUS_CODE = HTTPStatus.NOT_FOUND
    key: str


@dataclass(eq=False)
class StorageUnavailableError(StorageError):
    TEMPLATE = "storage {backend} failed on {key}: {reason}"
    STATUS_CODE = HTTPStatus.SERVICE_UNAVAILABLE
    backend: str
    key: str
    reason: str
