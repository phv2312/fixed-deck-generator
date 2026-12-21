from dataclasses import dataclass

from decks.models.holds import HOLD_RULES, HoldCode, HoldRule
from decks.models.review import content_hash


@dataclass(frozen=True)
class Hold:
    """One thing that stops the publish. Its id changes with the content that it is about."""

    id: str
    code: HoldCode
    slide_id: str | None = None
    detail: str = ""
    overridden: bool = False

    @classmethod
    def of(
        cls, code: HoldCode, slide_id: str | None = None, *, content: str = "", detail: str = ""
    ) -> "Hold":
        hold_id = content_hash(code, slide_id or "", content)
        return cls(hold_id, code, slide_id, detail)

    @property
    def rule(self) -> HoldRule:
        return HOLD_RULES[self.code]


@dataclass(frozen=True)
class DeckReadiness:
    """The holds of one revision of the deck."""

    revision: int
    holds: list[Hold]

    @property
    def open(self) -> list[Hold]:
        return [h for h in self.holds if not h.overridden]
