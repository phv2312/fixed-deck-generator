"""The verdicts of the reviewer, the overrides of the user and the published deck."""

import hashlib
from datetime import UTC, datetime
from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from decks.models.slides import Deck
from decks.models.theme import ThemeName

type FindingKind = Literal["fix", "ask", "note"]


def content_hash(*parts: str) -> str:
    """A short name of a text: one changed character gives another one."""
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()[:16]


class Finding(BaseModel):
    """One thing that the reviewer found on a slide."""

    kind: FindingKind = Field(
        description="`fix`: the writer can repair it. `ask`: only the user can decide. "
        "`note`: worth telling, but the slide can be shown as it is."
    )
    where: str = Field(description="The element, named by its text.")
    problem: str = Field(description="What is wrong. For `ask`, the question to the user.")
    fix: str = Field(description="A concrete change in layout terms. Empty when there is none.")

    @property
    def blocking(self) -> bool:
        return self.kind != "note"


class Review(BaseModel):
    """The answer of the reviewer about one slide."""

    passed: bool = Field(description="True only when no finding is `fix` or `ask`.")
    findings: list[Finding] = Field(description="At most 5, the worst first. Empty when good.")

    @property
    def blocking(self) -> list[Finding]:
        return [f for f in self.findings if f.blocking]

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.passed == bool(self.blocking):
            message = "a slide passes exactly when it has no `fix` and no `ask` finding"
            raise ValueError(message)
        return self


class Verdict(Review):
    """A review bound to the exact slide that the reviewer saw."""

    hash: str

    @staticmethod
    def hash_of(html: str, theme: ThemeName) -> str:
        return content_hash(theme, html)


class ReviewLog(BaseModel):
    """What the project knows about its slides (reviews.json)."""

    verdicts: dict[str, Verdict] = Field(default_factory=dict)  # by the hash of the slide
    overrides: list[str] = Field(default_factory=list)  # the ids of the holds that the user passed


class Publication(BaseModel):
    """The deck that the user approved, as one page (published.json)."""

    revision: int
    deck_hash: str
    html: str
    published_at: datetime = Field(default_factory=lambda: datetime.now(tz=UTC))

    @staticmethod
    def hash_of(deck: Deck) -> str:
        return content_hash(deck.theme, *(s.html for s in deck.slides))
