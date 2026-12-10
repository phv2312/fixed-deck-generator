from dataclasses import dataclass

from pydantic import BaseModel, Field

from decks.agents.models import LayoutIssue
from decks.models.slides import Slide


class CheckReport(BaseModel):
    """Layout issues of the deck or of one slide, and the repairs that are left."""

    ok: bool
    issues: list[LayoutIssue]
    repairs_remaining: int

    @classmethod
    def of(cls, issues: list[LayoutIssue], repairs_remaining: int) -> "CheckReport":
        ok = not any(i.severity == "error" for i in issues)
        return cls(ok=ok, issues=issues, repairs_remaining=repairs_remaining)


class DeckReport(BaseModel):
    """Small summary of a generation run. It holds no elements."""

    built: int
    failed: list[str]
    issues: list[LayoutIssue]
    warnings: list[str]
    revision: int = Field(exclude=True)  # for callers; the model does not need it


@dataclass(frozen=True)
class FallbackResult:
    slide: Slide | None
    warnings: list[str]
