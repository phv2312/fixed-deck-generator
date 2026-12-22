from collections.abc import Sequence

from pydantic_ai.messages import (
    BinaryContent,
    ModelMessage,
    ModelRequest,
    ModelRequestPart,
    ModelResponse,
    ModelResponsePart,
    SystemPromptPart,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserContent,
    UserPromptPart,
)

from decks.models.chat import Item


class ModelMessages:
    """The items of chat.json as messages of Pydantic AI.

    Items of other kinds, such as reasoning, are left out. So is a call without its output, or an
    output without its call: the model services reject half a pair.
    """

    def __init__(self) -> None:
        self._messages: list[ModelMessage] = []

    @classmethod
    def of(cls, items: Sequence[Item]) -> list[ModelMessage]:
        converted = cls()
        answered = {x["call_id"] for x in items if x.get("type") == "function_call_output"}
        names: dict[str, str] = {}
        for item in items:
            kind, role = item.get("type"), item.get("role")
            if kind == "function_call" and item["call_id"] in answered:
                names[item["call_id"]] = item["name"]
                converted._respond(ToolCallPart(item["name"], item["arguments"], item["call_id"]))
            elif kind == "function_call_output" and item["call_id"] in names:
                name = names[item["call_id"]]
                converted._request(ToolReturnPart(name, item["output"], item["call_id"]))
            elif role == "user":
                converted._request(UserPromptPart(cls._content(item["content"])))
            elif role in ("developer", "system"):
                converted._request(SystemPromptPart(cls._text(item["content"])))
            elif role == "assistant":
                converted._respond(TextPart(cls._text(item["content"])))
        return converted._messages

    def _request(self, part: ModelRequestPart) -> None:
        last = self._messages[-1] if self._messages else None
        if isinstance(last, ModelRequest):
            last.parts = [*last.parts, part]
        else:
            self._messages.append(ModelRequest(parts=[part]))

    def _respond(self, part: ModelResponsePart) -> None:
        last = self._messages[-1] if self._messages else None
        if isinstance(last, ModelResponse):
            last.parts = [*last.parts, part]
        else:
            self._messages.append(ModelResponse(parts=[part]))

    @staticmethod
    def _text(content: str | list[Item]) -> str:
        if isinstance(content, str):
            return content
        return "".join(part.get("text") or part.get("refusal") or "" for part in content)

    @staticmethod
    def _content(content: str | list[Item]) -> str | list[UserContent]:
        if isinstance(content, str):
            return content
        return [
            BinaryContent.from_data_uri(part["image_url"])
            if part["type"] == "input_image"
            else part["text"]
            for part in content
        ]
