from typing import Annotated

from fastapi import Depends

from decks.api.deck.services import DeckService
from decks.api.deps import ContainerDep


async def get_deck_service(container: ContainerDep) -> DeckService:
    return DeckService(
        container.repositories,
        element_ai=container.element_ai,
        pages=container.pages,
        writer=container.slide_writer,
        run_config=container.run_config,
        jobs=container.jobs,
    )


DeckServiceDep = Annotated[DeckService, Depends(get_deck_service)]
