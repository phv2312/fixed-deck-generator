from typing import Annotated

from fastapi import Depends

from decks.api.deps import ContainerDep
from decks.api.projects.services import ProjectService


async def get_project_service(container: ContainerDep) -> ProjectService:
    return ProjectService(container.repositories, container.jobs)


ProjectServiceDep = Annotated[ProjectService, Depends(get_project_service)]
