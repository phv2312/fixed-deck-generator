from pathlib import Path
from typing import ClassVar

from decks.api.usage.payloads import UsageResponse

EXAMPLES = Path(__file__).parent / "examples"


class UsageExamples:
    ONE: ClassVar[UsageResponse] = UsageResponse.model_validate_json(
        (EXAMPLES / "usage.json").read_text()
    )
