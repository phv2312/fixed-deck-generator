from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, ClassVar

from pydantic import BaseModel

from decks.models.elements import Element


@dataclass(frozen=True)
class BuilderSchema:
    description: str
    spec: dict[str, Any]


class BaseBuilder[SpecT: BaseModel](ABC):
    TYPE: ClassVar[str]
    DESCRIPTION: ClassVar[str]
    SPEC: type[SpecT]

    @abstractmethod
    def build(self, spec: SpecT) -> list[Element]: ...

    @classmethod
    def builder_schema(cls) -> BuilderSchema:
        return BuilderSchema(
            description=cls.DESCRIPTION,
            spec=cls.SPEC.model_json_schema(),
        )
