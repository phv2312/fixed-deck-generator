from pydantic import BaseModel

from decks.models.plan import Plan
from decks.models.theme import ThemeName


class PlanView(BaseModel):
    """What the interview agent reads about the plan in its instructions."""

    audience: str
    theme: ThemeName | None
    slides: list[str]
    missing: list[str]

    @classmethod
    def of(cls, plan: Plan) -> "PlanView":
        return cls(
            audience=plan.audience,
            theme=plan.theme,
            slides=[s.summary for s in plan.slides],
            missing=plan.missing,
        )
