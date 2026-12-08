from typing import Annotated

from fastapi import Depends

from decks.api.deck.services import DeckService
from decks.api.deps import ContainerDep


async def get_deck_service(container: ContainerDep) -> DeckService:
    return DeckService(
        container.repositories,
        element_ai=container.element_ai,
        slide_catalog=container.slide_catalog,
        templates=container.template_library,
    )


DeckServiceDep = Annotated[DeckService, Depends(get_deck_service)]
