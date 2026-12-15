from dataclasses import dataclass
from http import HTTPStatus

from decks.exceptions import AppError


@dataclass(eq=False)
class DeckApiError(AppError):
    pass


@dataclass(eq=False)
class SlideIndexNotFoundError(DeckApiError):
    TEMPLATE = "project {project_id} has no slide at index {index}"
    STATUS_CODE = HTTPStatus.NOT_FOUND
    project_id: str
    index: int


@dataclass(eq=False)
class StaleDeckRevisionError(DeckApiError):
    TEMPLATE = "the deck is at revision {current}, not {given}"
    STATUS_CODE = HTTPStatus.CONFLICT
    given: int
    current: int


@dataclass(eq=False)
class InvalidSlideHtmlError(DeckApiError):
    TEMPLATE = "the slide breaks the slide rules: {reasons}"
    STATUS_CODE = HTTPStatus.UNPROCESSABLE_ENTITY
    reasons: str
