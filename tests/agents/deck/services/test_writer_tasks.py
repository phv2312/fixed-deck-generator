import asyncio
from unittest.mock import AsyncMock, create_autospec

from pydantic_ai_harness.sub_agents import DelegationTasks

from decks.agents.deck.services.writer_tasks import WriterTasks


class Record:
    def __init__(self, task_id: str, project_id: str, status: str = "running") -> None:
        self.id, self.conversation_id, self.status = task_id, project_id, status


async def test_stop_cancels_the_running_writers_of_the_project_at_once() -> None:
    tasks = create_autospec(DelegationTasks, instance=True)
    tasks.records = {
        r.id: r
        for r in (Record("a", "p"), Record("b", "p"), Record("c", "p", "done"), Record("d", "q"))
    }
    started: list[str] = []
    both = asyncio.Event()

    async def cancel(task_id: str) -> None:
        started.append(task_id)
        if len(started) == 2:
            both.set()
        await both.wait()  # ends only when the other cancel started too
        message = "still closing"
        raise RuntimeError(message)

    tasks.cancel = AsyncMock(side_effect=cancel)

    async with asyncio.timeout(5):
        await WriterTasks(tasks).stop("p")

    assert started == ["a", "b"]
