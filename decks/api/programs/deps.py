from typing import Annotated

from fastapi import Depends

from decks.api.deps import ContainerDep
from decks.programs.services import Programs


async def get_programs(container: ContainerDep) -> Programs:
    return container.programs


ProgramsDep = Annotated[Programs, Depends(get_programs)]
