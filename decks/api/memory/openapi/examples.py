from typing import ClassVar

from decks.api.memory.payloads import KnowledgeItem, MemoryResponse


class MemoryExamples:
    ONE: ClassVar[MemoryResponse] = MemoryResponse(
        directives=["At most 5 bullets on a slide."],
        knowledge=[
            KnowledgeItem(id="k1", text="Revenue of 2025: 12 M.", source="Annual report 2025")
        ],
    )
