from typing import Annotated

from fastapi import Depends

from decks.api.deps import ContainerDep
from decks.api.uploads.models import UploadLimits
from decks.api.uploads.services import UploadService


async def get_upload_service(container: ContainerDep) -> UploadService:
    settings = container.settings
    limits = UploadLimits(settings.upload_max_bytes, settings.upload_max_count)
    return UploadService(container.repositories, container.image_describer, limits)


UploadServiceDep = Annotated[UploadService, Depends(get_upload_service)]
