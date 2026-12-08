from dataclasses import dataclass, fields
from typing import ClassVar


@dataclass
class PromptingError(Exception):
    TEMPLATE: ClassVar[str] = "prompt template error"

    def __str__(self) -> str:
        return self.TEMPLATE.format(**{f.name: getattr(self, f.name) for f in fields(self)})


@dataclass
class PromptTemplateNotFoundError(PromptingError):
    TEMPLATE = "prompt template {name} not found in {directory}"
    name: str
    directory: str


@dataclass
class PromptVariableMissingError(PromptingError):
    TEMPLATE = "prompt template {name} needs a value: {detail}"
    name: str
    detail: str
