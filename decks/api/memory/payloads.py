from typing import Self

from pydantic import BaseModel, ConfigDict, Field

from decks.limits import DIRECTIVES
from decks.models.memory import Directive, KnowledgeText, ProjectMemory, Source


class KnowledgeItem(BaseModel):
    """One fact that the assistant can look up."""

    id: str = Field(description="Entry id.")
    text: str = Field(description="The fact.")
    source: str = Field(description="Where it comes from.")


class MemoryResponse(BaseModel):
    """What a project keeps for the assistant."""

    directives: list[str] = Field(description="Rules that hold for every slide.")
    knowledge: list[KnowledgeItem] = Field(description="Facts, the oldest first.")

    @classmethod
    def from_memory(cls, memory: ProjectMemory) -> Self:
        knowledge = [KnowledgeItem(id=e.id, text=e.text, source=e.source) for e in memory.knowledge]
        return cls(directives=memory.directives, knowledge=knowledge)


class DirectivesUpdate(BaseModel):
    """Request body with all standing directives of a project."""

    model_config = ConfigDict(extra="forbid")

    directives: list[Directive] = Field(
        max_length=DIRECTIVES.value,
        description="They replace the directives before.",
        examples=[["At most 5 bullets on a slide."]],
    )


class KnowledgeCreate(BaseModel):
    """Request body to add one fact."""

    model_config = ConfigDict(extra="forbid")

    text: KnowledgeText = Field(description="The fact.", examples=["Revenue of 2025: 12 M."])
    source: Source = Field(description="Where it comes from.", examples=["Annual report 2025"])
