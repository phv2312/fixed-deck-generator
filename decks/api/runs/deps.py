from typing import Annotated

from fastapi import Depends

from decks.api.deps import ContainerDep
from decks.jobs.orchestrator import Orchestrator
from decks.jobs.services import DeckJobs


async def get_deck_jobs(container: ContainerDep) -> DeckJobs:
    return container.jobs


DeckJobsDep = Annotated[DeckJobs, Depends(get_deck_jobs)]


async def get_orchestrator(container: ContainerDep) -> Orchestrator:
    return container.orchestrator


OrchestratorDep = Annotated[Orchestrator, Depends(get_orchestrator)]
