"""A small model call for a question that the code cannot decide, with a closed set of answers."""

import asyncio
from collections.abc import Sequence

import structlog
from agents import Agent, RunConfig, Runner

from decks import limits
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.usage import UsageMeter

UNKNOWN = "unknown"
logger = structlog.get_logger()


class DecisionModel:
    def __init__(
        self,
        agent: Agent[None],
        prompts: DeckPrompts,
        run_config: RunConfig,
        *,
        timeout: float = limits.DECISION_SECONDS.value,
    ) -> None:
        self._agent = agent
        self._prompts = prompts
        self._run_config = run_config
        self._timeout = timeout

    async def decide(
        self, question: str, answers: Sequence[str], text: str, *, meter: UsageMeter
    ) -> str:
        """One of ``answers`` about ``text``, or ``UNKNOWN``. It never raises.

        An error, a timeout and a reply that is not one of the answers are all ``UNKNOWN``.
        ``answers`` are lower case.
        """
        message = self._prompts.decision(
            question, answers, text[: limits.DECISION_TEXT_CHARS.value]
        )
        try:
            async with asyncio.timeout(self._timeout):
                result = await Runner.run(
                    self._agent,
                    message,
                    run_config=self._run_config,
                    max_turns=limits.SINGLE_ANSWER_TURNS.value,
                )
        except Exception as error:  # the caller goes on as it did without the model
            meter.add_failed(error)
            logger.warning("decision_failed", error_type=type(error).__name__)
            return UNKNOWN
        meter.add(result.context_wrapper.usage)
        answer = str(result.final_output or "").strip().strip("\"'.`").lower()
        return answer if answer in answers else UNKNOWN
