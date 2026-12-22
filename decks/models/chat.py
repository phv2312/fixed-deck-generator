from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from decks import limits

# One item of the chat, in the form that chat.json stores.
type Item = dict[str, Any]


class Session(Protocol):
    async def get_items(self, limit: int | None = None) -> list[Item]:
        """The items, oldest first, or the newest ``limit`` of them."""
        ...

    async def add_items(self, items: list[Item]) -> None: ...


@dataclass(frozen=True)
class ChatHistory:
    """Cut the cost of the history that goes to the model.

    The session limit can cut the history at any item, and tool outputs of earlier turns can be
    large. The turn in progress is never changed.
    """

    items: Sequence[Item]

    ELIDED_NOTE = "\n...[output shortened to save context]"

    def trimmed(self, *, max_output_chars: int = limits.OLD_TOOL_OUTPUT_CHARS.value) -> list[Item]:
        """The items from the first turn on, with the tool outputs of earlier turns shortened."""
        # A turn starts with a message of the user, or with the deck state.
        starts = [i for i, x in enumerate(self.items) if x.get("role") in ("user", "developer")]
        first, last = (starts[0], starts[-1]) if starts else (0, 0)
        return [
            self._shortened(item, max_output_chars) if index < last else item
            for index, item in enumerate(self.items[first:], start=first)
        ]

    def _shortened(self, item: Item, limit: int) -> Item:
        output = item.get("output")
        if item.get("type") != "function_call_output" or not isinstance(output, str):
            return item
        if len(output) <= limit:
            return item
        return {**item, "output": output[:limit] + self.ELIDED_NOTE}
