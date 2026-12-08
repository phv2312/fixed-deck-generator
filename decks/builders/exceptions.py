from dataclasses import dataclass, fields
from http import HTTPStatus
from typing import ClassVar

from decks.exceptions import AppError


@dataclass
class BuilderError(Exception):
    TEMPLATE: ClassVar[str] = "builder error"

    def __str__(self) -> str:
        return self.TEMPLATE.format(**{f.name: getattr(self, f.name) for f in fields(self)})


@dataclass
class DuplicateSlideTypeError(BuilderError):
    TEMPLATE = "duplicate slide type: {kind}"
    kind: str


@dataclass(eq=False)
class TemplateNotFoundError(AppError):
    TEMPLATE = "template {template_id} does not exist"
    STATUS_CODE = HTTPStatus.NOT_FOUND
    template_id: str
