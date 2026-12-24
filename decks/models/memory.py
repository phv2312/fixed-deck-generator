from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from decks import limits

Directive = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=limits.DIRECTIVE_CHARS.value),
]


class ProjectMemory(BaseModel):
    """The standing directives of one project (memory.json)."""

    directives: list[Directive] = Field(default_factory=list)
