from typing import Annotated

from fastapi import Depends

from decks.api.deps import ContainerDep
from decks.api.usage.services import UsageService


async def get_usage_service(container: ContainerDep) -> UsageService:
    return UsageService(container.repositories)


UsageServiceDep = Annotated[UsageService, Depends(get_usage_service)]
