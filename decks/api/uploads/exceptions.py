from dataclasses import dataclass
from http import HTTPStatus

from decks.exceptions import AppError


@dataclass(eq=False)
class UploadError(AppError):
    pass


@dataclass(eq=False)
class UploadNotFoundError(UploadError):
    TEMPLATE = "picture {upload_id} does not exist in project {project_id}"
    STATUS_CODE = HTTPStatus.NOT_FOUND
    project_id: str
    upload_id: str


@dataclass(eq=False)
class UploadLimitError(UploadError):
    TEMPLATE = "the project already has {limit} pictures"
    STATUS_CODE = HTTPStatus.CONFLICT
    limit: int


@dataclass(eq=False)
class UploadTooLargeError(UploadError):
    TEMPLATE = "the file is larger than {limit} bytes"
    STATUS_CODE = HTTPStatus.REQUEST_ENTITY_TOO_LARGE
    limit: int


@dataclass(eq=False)
class UnsupportedMediaError(UploadError):
    TEMPLATE = "the file must be a readable PNG, JPEG or WebP picture of at most {pixels} pixels"
    STATUS_CODE = HTTPStatus.UNPROCESSABLE_ENTITY
    pixels: int
