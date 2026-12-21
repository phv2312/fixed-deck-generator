from typing import Annotated

from fastapi import Depends

from decks.api.deps import ContainerDep
from decks.jobs.services import DeckJobs


async def get_deck_jobs(container: ContainerDep) -> DeckJobs:
    return container.jobs


DeckJobsDep = Annotated[DeckJobs, Depends(get_deck_jobs)]
