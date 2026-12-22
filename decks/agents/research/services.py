"""Write a program, and answer its calls."""

from collections.abc import Mapping

from agents import Agent, AgentsException, RunConfig, RunHooks, Runner
from pydantic import JsonValue

from decks import limits
from decks.agents.exceptions import CallFailedError
from decks.agents.research.fetch import Fetcher
from decks.agents.research.models import ReplySchema
from decks.agents.research.prompts import ResearchPrompts
from decks.programs.models import CallKind, Schema


class ResearchService:
    def __init__(
        self,
        author: Agent[None],
        researcher: Agent[Fetcher],
        asker: Agent[Fetcher],
        *,
        fetcher: Fetcher,
        run_config: RunConfig,
    ) -> None:
        self._author = author
        self._researcher = researcher
        self._asker = asker
        self._fetcher = fetcher
        self._run_config = run_config
        self._prompts = ResearchPrompts()

    async def write(self, goal: str, args: Mapping[str, object], *, hooks: RunHooks) -> str:
        """The script of a program for ``goal``."""
        result = await Runner.run(
            self._author,
            self._prompts.goal(goal, args),
            run_config=self._run_config,
            max_turns=limits.PROGRAM_AUTHOR_TURNS.value,
            hooks=hooks,
        )
        text = str(result.final_output or "").strip()
        script = text.removeprefix("```python").removeprefix("```").removesuffix("```").strip()
        if not script or len(script) > limits.PROGRAM_SCRIPT_CHARS.value:
            raise CallFailedError(reason="the script is empty or too long")
        return script

    async def answer(
        self, kind: CallKind, prompt: str, schema: Schema | None, *, hooks: RunHooks
    ) -> JsonValue:
        """The answer to one ``task`` or ``ask``. Raise ``CallFailedError`` when there is none."""
        shape = ReplySchema(schema) if schema else None
        error = ""
        for _ in range(limits.PROGRAM_CALL_ATTEMPTS.value):
            message = self._prompts.call(prompt, shape.text if shape else "", error)
            reply = await self._reply(kind, message, hooks)
            if shape is None:
                return reply
            try:
                return shape.parse(reply)
            except ValueError as refused:
                error = str(refused)[: limits.ERROR_DETAIL_CHARS.value]
        raise CallFailedError(error)

    async def _reply(self, kind: CallKind, message: str, hooks: RunHooks) -> str:
        task = kind == "task"
        try:
            result = await Runner.run(
                self._researcher if task else self._asker,
                message,
                context=self._fetcher,
                run_config=self._run_config,
                max_turns=(limits.PROGRAM_TASK_TURNS if task else limits.SINGLE_ANSWER_TURNS).value,
                hooks=hooks,
            )
        except AgentsException as error:  # too many turns, or an answer that the SDK refuses
            raise CallFailedError(type(error).__name__) from error
        return str(result.final_output or "")
