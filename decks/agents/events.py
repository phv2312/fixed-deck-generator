import asyncio
from collections.abc import AsyncIterator

from decks.agents.models import Done, StreamEvent


class EventSink:
    def __init__(self) -> None:
        self._queue: asyncio.Queue[StreamEvent | None] = asyncio.Queue()
        self._seen: set[str] = set()

    def has_emitted(self, event_type: str) -> bool:
        return event_type in self._seen

    async def emit(self, event: StreamEvent) -> None:
        self._seen.add(event.type)
        await self._queue.put(event)

    async def close(self) -> None:
        await self._queue.put(Done())
        await self._queue.put(None)

    async def events(self) -> AsyncIterator[StreamEvent]:
        while (event := await self._queue.get()) is not None:
            yield event
