"""Errors raised by the plan models.

``ModelError`` derives from ``ValueError``. Pydantic turns a ``ValueError`` raised in a
validator into a ``ValidationError``, so bad input still fails validation.
"""

from dataclasses import dataclass, fields
from typing import ClassVar


@dataclass
class ModelError(ValueError):
    TEMPLATE: ClassVar[str] = "model error"

    def __str__(self) -> str:
        return self.TEMPLATE.format(**{f.name: getattr(self, f.name) for f in fields(self)})


@dataclass
class InvalidSlideCountError(ModelError):
    TEMPLATE = "slide_count {value} is not a positive whole number, such as 8"
    value: str


@dataclass
class InvalidThemeError(ModelError):
    TEMPLATE = "theme {theme} is not available, use one of: {allowed}"
    theme: str
    allowed: list[str]
