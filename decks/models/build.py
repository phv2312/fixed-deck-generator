from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

type Phase = Literal["draft", "interviewing", "review", "approved", "generating", "generated"]

# The phases that the build writes. The other phases come from the plan: see ``Plan.phase``.
BUILD_PHASES: frozenset[Phase] = frozenset({"generating", "generated"})


class BuildState(BaseModel):
    """The phase that the build wrote."""

    phase: Phase = "draft"


class ProjectInfo(BaseModel):
    """Metadata of a project."""

    id: str
    name: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(tz=UTC))
