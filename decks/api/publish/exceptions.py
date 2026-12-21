from dataclasses import dataclass
from http import HTTPStatus

from decks.exceptions import AppError


@dataclass(eq=False)
class PublishError(AppError):
    pass


@dataclass(eq=False)
class HoldNotFoundError(PublishError):
    TEMPLATE = "there is no hold {hold_id}: the slide changed, or the hold is gone"
    STATUS_CODE = HTTPStatus.NOT_FOUND
    hold_id: str


@dataclass(eq=False)
class HoldFixedError(PublishError):
    TEMPLATE = "this hold cannot be overridden: {reason}; {way_forward}"
    STATUS_CODE = HTTPStatus.CONFLICT
    reason: str
    way_forward: str


@dataclass(eq=False)
class PublishHeldError(PublishError):
    TEMPLATE = "the deck cannot be published: {holds}"
    STATUS_CODE = HTTPStatus.CONFLICT
    holds: str


@dataclass(eq=False)
class PublicationMissingError(PublishError):
    TEMPLATE = "the deck was never published"
    STATUS_CODE = HTTPStatus.NOT_FOUND
