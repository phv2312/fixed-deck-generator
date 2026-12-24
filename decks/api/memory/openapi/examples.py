from typing import ClassVar

from decks.api.memory.payloads import MemoryResponse


class MemoryExamples:
    ONE: ClassVar[MemoryResponse] = MemoryResponse(directives=["At most 5 bullets on a slide."])
