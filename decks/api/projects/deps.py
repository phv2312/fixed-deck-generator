from typing import Annotated

from fastapi import Depends

from decks.agents.deck.services.writer_tasks import WriterTasks
from decks.api.deps import ContainerDep
from decks.api.projects.services import ProjectService


async def get_project_service(container: ContainerDep) -> ProjectService:
    return ProjectService(container.repositories, WriterTasks(container.tasks))


ProjectServiceDep = Annotated[ProjectService, Depends(get_project_service)]
