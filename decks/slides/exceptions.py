from dataclasses import dataclass
from http import HTTPStatus

from decks.exceptions import AppError


@dataclass(eq=False)
class SlidesError(AppError):
    """Base class of the slide HTML errors."""


@dataclass(eq=False)
class ChromeNotFoundError(SlidesError):
    TEMPLATE = "Chrome or Chromium is not installed; install it or set CHROME_PATH"


@dataclass(eq=False)
class ChromeFailedError(SlidesError):
    TEMPLATE = "Chrome gave no result: {detail}"
    detail: str


@dataclass(eq=False)
class SlideParseError(SlidesError):
    TEMPLATE = "the text has no <section> element"
    STATUS_CODE = HTTPStatus.UNPROCESSABLE_ENTITY
