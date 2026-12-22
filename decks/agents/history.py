from typing import Any, cast

from agents.items import TResponseInputItem
from agents.run_config import CallModelData, ModelInputData

from decks import limits
from decks.models.chat import ChatHistory, Item

ELIDED_NOTE = ChatHistory.ELIDED_NOTE


class HistoryTrimmer:
    """``ChatHistory.trimmed`` as a ``RunConfig.call_model_input_filter``."""

    def __init__(self, *, max_output_chars: int = limits.OLD_TOOL_OUTPUT_CHARS.value) -> None:
        self._max_output_chars = max_output_chars

    def __call__(self, data: CallModelData[Any]) -> ModelInputData:
        return ModelInputData(
            input=self.trim(data.model_data.input), instructions=data.model_data.instructions
        )

    def trim(self, items: list[TResponseInputItem]) -> list[TResponseInputItem]:
        history = ChatHistory(cast(list[Item], items))
        return cast(
            list[TResponseInputItem], history.trimmed(max_output_chars=self._max_output_chars)
        )
