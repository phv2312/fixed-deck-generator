import asyncio
from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends, Request

from decks.agents.exceptions import TurnInProgressError
from decks.api.exceptions import ContainerNotStartedError
from decks.api.projects.payloads import ProjectId
from decks.container import Container


async def get_container(request: Request) -> Container:
    try:
        return request.app.state.container
    except AttributeError as error:
        raise ContainerNotStartedError from error


ContainerDep = Annotated[Container, Depends(get_container)]


async def lock_project(project_id: ProjectId, request: Request) -> AsyncGenerator[None]:
    lock: asyncio.Lock = request.app.state.project_locks[project_id]
    if lock.locked():
        raise TurnInProgressError(project_id)
    async with lock:
        yield


ProjectLock = Depends(lock_project)
