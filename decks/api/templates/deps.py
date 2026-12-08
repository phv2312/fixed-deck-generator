from typing import Annotated

from fastapi import Depends

from decks.api.deps import ContainerDep
from decks.api.templates.services import TemplateService


async def get_template_service(container: ContainerDep) -> TemplateService:
    return TemplateService(container.template_library)


TemplateServiceDep = Annotated[TemplateService, Depends(get_template_service)]
