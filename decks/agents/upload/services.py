import asyncio

import structlog
from pydantic_ai import Agent, BinaryImage, UsageLimits

from decks import limits
from decks.agents.usage import RunTokens, UsageMeter

logger = structlog.get_logger()


class ImageDescriber:
    def __init__(
        self, agent: Agent[object, str], *, timeout: float = limits.DESCRIBE_SECONDS.value
    ) -> None:
        self._agent = agent
        self._timeout = timeout

    async def describe(self, data: bytes, mime: str, meter: UsageMeter) -> str | None:
        """Say what the picture shows, or ``None`` when the model cannot. It never raises."""
        try:
            async with asyncio.timeout(self._timeout):
                result = await self._agent.run(
                    [BinaryImage(data, media_type=mime)],
                    usage_limits=UsageLimits(request_limit=limits.SINGLE_ANSWER_TURNS.value),
                )
        except Exception as error:  # the upload must not fail because the model did
            meter.add_failed(error)
            logger.warning("picture_description_failed", error_type=type(error).__name__)
            return None
        meter.add(RunTokens.of(result.usage))
        return result.output.strip() or None
