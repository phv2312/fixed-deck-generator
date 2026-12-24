from typing import Self

from pydantic import BaseModel, ConfigDict, Field

from decks.limits import DIRECTIVES
from decks.models.memory import Directive, ProjectMemory


class MemoryResponse(BaseModel):
    """What a project keeps for the assistant."""

    directives: list[str] = Field(description="Rules that hold for every slide.")

    @classmethod
    def from_memory(cls, memory: ProjectMemory) -> Self:
        return cls(directives=memory.directives)


class DirectivesUpdate(BaseModel):
    """Request body with all standing directives of a project."""

    model_config = ConfigDict(extra="forbid")

    directives: list[Directive] = Field(
        max_length=DIRECTIVES.value,
        description="They replace the directives before.",
        examples=[["At most 5 bullets on a slide."]],
    )
