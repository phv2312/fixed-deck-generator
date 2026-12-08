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
class ElementIdNotFoundError(DeckApiError):
    TEMPLATE = "slide {index} has no element {element_id}"
    STATUS_CODE = HTTPStatus.NOT_FOUND
    index: int
    element_id: str


@dataclass(eq=False)
class InvalidElementChangeError(DeckApiError):
    TEMPLATE = "element {element_id} cannot take this change: {reason}"
    STATUS_CODE = HTTPStatus.UNPROCESSABLE_ENTITY
    element_id: str
    reason: str


@dataclass(eq=False)
class StaleDeckRevisionError(DeckApiError):
    TEMPLATE = "the deck is at revision {current}, not {given}"
    STATUS_CODE = HTTPStatus.CONFLICT
    given: int
    current: int
