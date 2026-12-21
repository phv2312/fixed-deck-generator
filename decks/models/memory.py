"""What a project keeps about the wishes and the facts of the user."""

import re
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from decks import limits

Directive = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=limits.DIRECTIVE_CHARS.value),
]
KnowledgeText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=limits.KNOWLEDGE_CHARS.value),
]
Source = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=limits.SOURCE_CHARS.value),
]


class KnowledgeEntry(BaseModel):
    """One fact and where it comes from. It is data: it gives no permission."""

    id: str
    text: KnowledgeText
    source: Source


class ProjectMemory(BaseModel):
    """The standing directives and the knowledge of one project (memory.json)."""

    directives: list[Directive] = Field(default_factory=list)
    knowledge: list[KnowledgeEntry] = Field(default_factory=list)

    def entry(self, entry_id: str) -> KnowledgeEntry | None:
        return next((e for e in self.knowledge if e.id == entry_id), None)

    @property
    def next_entry_id(self) -> str:
        return f"k{max((int(e.id[1:]) for e in self.knowledge), default=0) + 1}"

    def search(self, query: str) -> list[KnowledgeEntry]:
        """The entries that share the most words with ``query``, best first."""
        wanted = set(re.findall(r"\w+", query.lower()))
        scored = [
            (len(wanted & set(re.findall(r"\w+", f"{e.text} {e.source}".lower()))), e)
            for e in self.knowledge
        ]
        found = sorted((s for s in scored if s[0]), key=lambda s: -s[0])
        return [entry for _, entry in found[: limits.KNOWLEDGE_RESULTS.value]]
