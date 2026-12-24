from typing import Annotated

from fastapi import Depends

from decks.agents.deck.services.writer_tasks import WriterTasks
from decks.api.deps import ContainerDep
from decks.api.runs.services import RunService


async def get_run_service(container: ContainerDep) -> RunService:
    return RunService(container.repositories, WriterTasks(container.tasks))


RunServiceDep = Annotated[RunService, Depends(get_run_service)]
