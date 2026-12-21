from pathlib import Path
from typing import ClassVar

from decks.api.runs.payloads import QuestionsResponse, RunResponse

EXAMPLES = Path(__file__).parent / "examples"


class RunExamples:
    ONE: ClassVar[RunResponse] = RunResponse.model_validate_json(
        (EXAMPLES / "run.json").read_text()
    )
    QUESTIONS: ClassVar[QuestionsResponse] = QuestionsResponse.model_validate_json(
        (EXAMPLES / "questions.json").read_text()
    )
