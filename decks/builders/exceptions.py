from dataclasses import dataclass, fields
from http import HTTPStatus
from typing import ClassVar

from decks.exceptions import AppError


@dataclass
class BuilderError(Exception):
    """Base class of builder errors. Subclasses set ``TEMPLATE`` and typed fields."""

    TEMPLATE: ClassVar[str] = "builder error"

    def __str__(self) -> str:
        return self.TEMPLATE.format(**{f.name: getattr(self, f.name) for f in fields(self)})


@dataclass
class DuplicateSlideTypeError(BuilderError):
    """Raised when two builders claim the same slide type."""

    TEMPLATE = "duplicate slide type: {kind}"
    kind: str


@dataclass(eq=False)
class TemplateNotFoundError(AppError):
    """Raised when the library has no template with the given id."""

    TEMPLATE = "template {template_id} does not exist"
    STATUS_CODE = HTTPStatus.NOT_FOUND
    template_id: str
