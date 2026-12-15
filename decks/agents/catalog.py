from pydantic import BaseModel

from decks.builders import REGISTRY
from decks.builders.base import BaseBuilder
from decks.builders.registry import Registry

# Spec fields use `dict` or a union of shapes, so strict JSON schema output cannot represent them.
NON_STRICT_KINDS = frozenset({"chart"})
FALLBACK_KIND = "cards"


class SlideCatalog:
    def __init__(self, registry: Registry = REGISTRY) -> None:
        self._registry = registry

    def __contains__(self, kind: object) -> bool:
        return kind in self._registry

    @property
    def kinds(self) -> list[str]:
        return list(self._registry)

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
