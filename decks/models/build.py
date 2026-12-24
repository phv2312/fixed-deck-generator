from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

type Phase = Literal["draft", "interviewing", "review", "approved", "generating", "generated"]


class ProjectInfo(BaseModel):
    """Metadata of a project."""

    id: str
    name: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(tz=UTC))
