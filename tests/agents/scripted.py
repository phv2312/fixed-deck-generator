from collections.abc import Sequence
from dataclasses import dataclass

from pydantic import ValidationError

from decks.agents.engine import AgentSpec, Engine, ModelAnswer, TurnStream
from decks.agents.exceptions import ModelRunError
from decks.models.chat import Item, Session
from decks.models.usage import TokenUsage


@dataclass(frozen=True)
class AskCall:
    input: list[Item]


class ScriptedEngine(Engine):
    """Answer ``ask`` with the next of ``replies``: a text, or an error to raise."""

    def __init__(self, replies: Sequence[str | Exception] = ()) -> None:
        self._replies = list(replies)
        self.calls: list[AskCall] = []

    @property
    def history_limit(self) -> int | None:
        return None

    @property
    def prompt_cache_seconds(self) -> float:
        return 0

    @property
    def remaining(self) -> int:
        return len(self._replies)

    def assert_complete(self) -> None:
        assert not self._replies, f"{len(self._replies)} replies are left"

    async def ask(self, agent: AgentSpec[None], items: str | list[Item]) -> ModelAnswer:
        asked = [{"role": "user", "content": items}] if isinstance(items, str) else list(items)
        self.calls.append(AskCall(asked))
        reply = self._replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        usage = TokenUsage(requests=1)
        output: object = reply
        if agent.output_type is not None:
            try:
                output = agent.output_type.model_validate_json(reply)
            except ValidationError as error:
                raise ModelRunError(kind="InvalidOutput", detail=str(error), usage=usage) from error
        history = [*asked, {"role": "assistant", "content": reply}]
        return ModelAnswer(output=output, usage=usage, history=history)

    def stream[ContextT](
        self,
        agent: AgentSpec[ContextT],
        turn: list[Item],
        *,
        context: ContextT,
        session: Session,
        max_turns: int,
    ) -> TurnStream:
        raise NotImplementedError
