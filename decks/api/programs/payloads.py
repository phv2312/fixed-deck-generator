import json
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from decks.limits import MESSAGE_CHARS
from decks.programs.models import Program, ProgramStatus


class ProgramCreate(BaseModel):
    """Request body to start a program."""

    model_config = ConfigDict(extra="forbid")

    goal: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=MESSAGE_CHARS.value),
    ] = Field(description="What to find out or to prepare.", examples=["Check the 2025 figures."])


class ProgramResponse(BaseModel):
    """One program of a project."""

    id: str = Field(description="Program id.")
    goal: str = Field(description="What the user asked for.")
    status: ProgramStatus = Field(
        description="It goes on while it is `writing` or `running`. A `waiting` program asked "
        "a question."
    )
    calls: int = Field(description="The `task` and `ask` calls that have an answer.")
    bound: int = Field(description="The calls that it may make before it asks the user.")
    result: str | None = Field(description="The result as text, or null.")
    error: str = Field(description="Why it failed, or empty.")

    @classmethod
    def from_program(cls, program: Program | None) -> Self | None:
        if program is None:
            return None
        result = program.result
        if result is not None and not isinstance(result, str):
            result = json.dumps(result, ensure_ascii=False, indent=2)
        return cls(
            id=program.id,
            goal=program.goal,
            status=program.status,
            calls=len(program.journal),
            bound=program.bound,
            result=result,
            error=program.error,
        )
