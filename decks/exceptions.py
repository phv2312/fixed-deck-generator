from dataclasses import dataclass, fields
from http import HTTPStatus
from typing import ClassVar


@dataclass(eq=False)
class AppError(Exception):
    TEMPLATE: ClassVar[str] = "app error"
    STATUS_CODE: ClassVar[HTTPStatus] = HTTPStatus.INTERNAL_SERVER_ERROR

    def __str__(self) -> str:
        return self.TEMPLATE.format(**{f.name: getattr(self, f.name) for f in fields(self)})
