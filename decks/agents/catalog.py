from pydantic import BaseModel

from decks.builders import REGISTRY
from decks.builders.base import BaseBuilder
from decks.builders.registry import Registry

# Spec fields use `dict` or a union of shapes, so strict JSON schema output cannot represent them.
NON_STRICT_KINDS = frozenset({"exhibit", "twocharts"})
FALLBACK_KIND = "content"

# Kinds that were merged into another kind. A saved plan that names one still builds.
KIND_ALIASES: dict[str, str] = {
    "agenda_list": "agenda",
    "target": "pyramid",
    "photo": "figure",
    "gallery": "figure",
    "quote": "statement",
    "bignumber": "statement",
    "icons": "panels",
    "team": "contact",
    "checklist": "steps",
    "phases": "process",
    "gates": "process",
    "roadmap": "gantt",
    "heatmap": "evaluation",
    "growth": "exhibit",
    "benchmark": "exhibit",
    "butterfly": "exhibit",
    "progress": "tracker",
    "nownextlater": "panels",
    "forcefield": "forandagainst",
    "kanban": "panels",
}


class SlideCatalog:
    def __init__(self, registry: Registry = REGISTRY) -> None:
        self._registry = registry

    def __contains__(self, kind: object) -> bool:
        return kind in self._registry

    def resolve(self, kind: str | None) -> str | None:
        if kind is None:
            return None
        return kind if kind in self._registry else KIND_ALIASES.get(kind, kind)

    def builder(self, kind: str) -> BaseBuilder[BaseModel]:
        return self._registry[kind].builder

    def family_of(self, kind: str) -> str:
        return self._registry.family_of(kind)

    def required_fields(self, kind: str) -> list[str]:
        schema = self._registry[kind].builder.SPEC.model_json_schema()
        return [f for f in schema.get("required", []) if f != "type"]

    def shows_picture(self, kind: str) -> bool:
        return "image" in self._registry[kind].builder.SPEC.model_fields

    @property
    def picture_kinds(self) -> list[str]:
        return [kind for kind in self._registry if self.shows_picture(kind)]

    def strict(self, kind: str) -> bool:
        return kind not in NON_STRICT_KINDS

    @property
    def prompt(self) -> str:
        lines = []
        for kind in self._registry:
            builder = self.builder(kind)
            required = ", ".join(self.required_fields(kind))
            lines.append(f"- {kind}: {builder.DESCRIPTION} [needs: {required}]")
        return "\n".join(lines)
