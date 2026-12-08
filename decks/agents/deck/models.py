from dataclasses import dataclass

from pydantic import BaseModel

from decks.agents.models import LayoutIssue
from decks.models.slides import Slide


class CheckReport(BaseModel):
    """Result of a deck check. It reports issues; it never raises."""

    ok: bool
    issues: list[LayoutIssue]
    repairs_remaining: int


class DeckReport(BaseModel):
    """Small summary of a generation run. It holds no elements."""

    built: int
    failed: list[str]
    issues: list[LayoutIssue]
    warnings: list[str]
    revision: int


class FixResult(BaseModel):
    """Result of rebuilding one slide with instructions."""

    slide_id: str
    issues: list[LayoutIssue]
    repairs_remaining: int


@dataclass(frozen=True)
class FallbackResult:
    slide: Slide | None
    warnings: list[str]
