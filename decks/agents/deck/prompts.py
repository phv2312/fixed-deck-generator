from pathlib import Path

from decks.agents.deck.models import FewShot, SlideBrief
from decks.models.theme import TOKEN_ROLES
from decks.prompting.services import PromptTemplates
from decks.slides.models import Issue

TEMPLATE_DIR = Path(__file__).parent / "templates"
FEWSHOT_DIR = Path(__file__).parent / "fewshot"
FEWSHOT_ORDER = ("cover", "ring", "lanes", "code", "cards", "tradeoff")


class DeckPrompts:
    """The prompts of the deck agent, the slide writer and the slide reviewer."""

    def __init__(self, templates: PromptTemplates | None = None) -> None:
        self._templates = templates or PromptTemplates(TEMPLATE_DIR)

    def deck(self, *, uploads: str) -> str:
        return self._templates.render("deck.j2", uploads=uploads)

    def writer(self) -> str:
        tokens = [{"name": name, "role": role} for name, role in TOKEN_ROLES.items()]
        return self._templates.render(
            "slide_writer.j2", tokens=tokens, examples=self._examples()
        ).rstrip()

    def slide(self, brief: SlideBrief) -> str:
        return self._templates.render("slide_brief.j2", brief=brief)

    def retry(self, issues: list[Issue]) -> str:
        return self._templates.render("slide_retry.j2", issues=issues)

    @property
    def reviewer(self) -> str:
        return self._templates.render("slide_reviewer.j2")

    def review(self, brief: str) -> str:
        return self._templates.render("slide_review.j2", brief=brief)

    def _examples(self) -> list[FewShot]:
        """An example is ``<name>.json`` (input) and ``<name>.html`` (output) in ``fewshot/``."""
        return [
            FewShot(
                name=name,
                input=(FEWSHOT_DIR / f"{name}.json").read_text(encoding="utf-8").strip(),
                html=(FEWSHOT_DIR / f"{name}.html").read_text(encoding="utf-8").strip(),
            )
            for name in FEWSHOT_ORDER
        ]
