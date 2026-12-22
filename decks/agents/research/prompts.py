import json
from collections.abc import Mapping
from pathlib import Path

from decks.prompting.services import PromptTemplates

TEMPLATE_DIR = Path(__file__).parent / "templates"


class ResearchPrompts:
    """The prompts of the program author and of the agents that answer its calls."""

    def __init__(self, templates: PromptTemplates | None = None) -> None:
        self._templates = templates or PromptTemplates(TEMPLATE_DIR)

    @property
    def author(self) -> str:
        return self._templates.render("program_author.j2")

    @property
    def researcher(self) -> str:
        return self._templates.render("researcher.j2")

    @property
    def asker(self) -> str:
        return self._templates.render("asker.j2")

    def goal(self, goal: str, args: Mapping[str, object]) -> str:
        return self._templates.render(
            "program_goal.j2", goal=goal, args=json.dumps(args, ensure_ascii=False)
        )

    def call(self, prompt: str, schema: str, error: str) -> str:
        return self._templates.render("call.j2", prompt=prompt, schema=schema, error=error)
