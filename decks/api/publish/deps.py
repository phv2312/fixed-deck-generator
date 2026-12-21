from typing import Annotated

from fastapi import Depends

from decks.api.deps import ContainerDep
from decks.api.publish.services import PublishService


async def get_publish_service(container: ContainerDep) -> PublishService:
    return PublishService(
        container.repositories,
        jobs=container.jobs,
        checker=container.checker,
        reviewer=container.reviewer,
        pages=container.pages,
    )


PublishServiceDep = Annotated[PublishService, Depends(get_publish_service)]
