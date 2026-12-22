"""Items of the OpenAI Agents SDK as the content of one Claude user message.

The Claude Agent SDK takes no earlier assistant or tool turns, so the conversation before the
new input goes into the message as a record.
"""

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Any, Self, cast

from agents.items import TResponseInputItem

RECORD_HEADER = (
    "The conversation so far, as a record. Do not copy its tags: call tools only through the "
    "tool interface.\n<record>"
)
RECORD_FOOTER = "</record>\nWhat is new:"


@dataclass(frozen=True)
class ClaudePrompt:
    content: list[dict[str, Any]]

    async def messages(self) -> AsyncIterator[dict[str, Any]]:
        """The prompt as the input stream of the Claude Agent SDK."""
        yield {
            "type": "user",
            "message": {"role": "user", "content": self.content},
            "parent_tool_use_id": None,
        }

    @classmethod
    def of(
        cls, new: str | Sequence[TResponseInputItem], *, history: Sequence[TResponseInputItem] = ()
    ) -> Self:
        """The message for ``new`` input after ``history``.

        Without ``history``, the last item of a list is the new input and the others are it.
        """
        if isinstance(new, str):
            new = [{"role": "user", "content": new}]
        if not history:
            history, new = new[:-1], new[-1:]
        past = [block for item in history for block in cls._blocks(item)]
        if not past and len(new) == 1:
            return cls(cls._parts(cast(dict[str, Any], new[0]).get("content")))
        fresh = [block for item in new for block in cls._blocks(item)]
        if past:
            past = [cls._text(RECORD_HEADER), *past, cls._text(RECORD_FOOTER)]
        return cls([*past, *fresh])

    @classmethod
    def _blocks(cls, item: TResponseInputItem) -> list[dict[str, Any]]:
        raw = cast(dict[str, Any], item)
        kind, role = raw.get("type"), raw.get("role")
        if kind == "function_call":
            return [cls._text(f'<tool_call name="{raw["name"]}">{raw["arguments"]}</tool_call>')]
        if kind == "function_call_output":
            return [cls._text(f"<tool_result>{raw['output']}</tool_result>")]
        if role is None:  # reasoning of another backend
            return []
        parts = cls._parts(raw.get("content"))
        return [cls._text(f"<{role}>"), *parts, cls._text(f"</{role}>")]

    @classmethod
    def _parts(cls, content: object) -> list[dict[str, Any]]:
        if isinstance(content, str):
            return [cls._text(content)]
        blocks = []
        for part in cast(list[dict[str, Any]], content or []):
            if part.get("type") == "input_image":
                header, data = str(part["image_url"]).split(",", 1)
                media = header.removeprefix("data:").split(";")[0]
                source = {"type": "base64", "media_type": media, "data": data}
                blocks.append({"type": "image", "source": source})
            elif text := part.get("text"):
                blocks.append(cls._text(str(text)))
        return blocks

    @staticmethod
    def _text(text: str) -> dict[str, Any]:
        return {"type": "text", "text": text}
