import asyncio
import base64

import structlog
from agents import Agent
from agents.items import TResponseInputItem

from decks import limits
from decks.agents.engine import AgentEngine
from decks.agents.usage import UsageMeter

logger = structlog.get_logger()


class ImageDescriber:
    def __init__(
        self,
        agent: Agent[None],
        engine: AgentEngine,
        *,
        timeout: float = limits.DESCRIBE_SECONDS.value,
    ) -> None:
        self._agent = agent
        self._engine = engine
        self._timeout = timeout

    async def describe(self, data: bytes, mime: str, meter: UsageMeter) -> str | None:
        """Say what the picture shows, or ``None`` when the model cannot. It never raises."""
        url = f"data:{mime};base64,{base64.b64encode(data).decode()}"
        message: list[TResponseInputItem] = [
            {
                "role": "user",
                "content": [{"type": "input_image", "image_url": url, "detail": "auto"}],
            }
        ]
        try:
            async with asyncio.timeout(self._timeout):
                answer = await self._engine.ask(self._agent, message)
        except Exception as error:  # the upload must not fail because the model did
            meter.add_failed(error)
            logger.warning("picture_description_failed", error_type=type(error).__name__)
            return None
        meter.add(answer.usage)
        return str(answer.output or "").strip() or None
