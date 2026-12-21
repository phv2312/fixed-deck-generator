"""Which deployment writes a slide: its type gives its difficulty, the difficulty a deployment."""

from dataclasses import dataclass
from typing import Literal

from decks import limits
from decks.agents.deck.models import SlideType

type Difficulty = Literal["easy", "normal", "hard"]

DIFFICULTIES: tuple[Difficulty, ...] = ("easy", "normal", "hard")  # the easiest first
SLIDE_DIFFICULTY: dict[SlideType, Difficulty] = {
    "cover": "easy",
    "closing": "easy",
    "text": "normal",
    "picture": "normal",
    "table": "normal",
    "chart": "hard",  # boxes and arcs that must match the figures
    "diagram": "hard",  # connectors that must not cross a box or a text
}


@dataclass(frozen=True)
class Deployments:
    """The writer deployments. A difficulty without its own uses ``normal``."""

    normal: str
    easy: str | None = None
    hard: str | None = None

    def own(self, difficulty: Difficulty) -> str | None:
        return {"easy": self.easy, "normal": self.normal, "hard": self.hard}[difficulty]


@dataclass(frozen=True)
class Route:
    """The deployment for one try of a slide, and why."""

    deployment: str
    reason: str

    @classmethod
    def of(
        cls, slide_type: SlideType, deployments: Deployments, *, escalations: int = 0
    ) -> "Route":
        """The route of a slide. Each failed try asks for one ``escalations`` more."""
        base = DIFFICULTIES.index(SLIDE_DIFFICULTY[slide_type])
        steps = min(escalations, limits.ESCALATIONS.value, len(DIFFICULTIES) - 1 - base)
        difficulty = DIFFICULTIES[base + steps]
        deployment = deployments.own(difficulty) or deployments.normal
        reason = f"{slide_type} slide is {DIFFICULTIES[base]}"
        if steps:
            reason += f", raised to {difficulty} after failed tries"
        reason += f": deployment {deployment}"
        if deployments.easy is None and deployments.hard is None:
            reason += " (the only writer deployment, so every level uses it)"
        elif deployments.own(difficulty) is None:
            reason += f" (no {difficulty} deployment is set)"
        return cls(deployment, reason)
