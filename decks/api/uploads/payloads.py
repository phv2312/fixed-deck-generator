from typing import Annotated, Self

from fastapi import Path
from pydantic import BaseModel, Field

from decks.models.upload import UploadManifest, UploadMime

CONTENT_URL = "/api/v1/projects/{project_id}/uploads/{upload_id}/content"

UploadId = Annotated[
    str,
    Path(pattern=r"^u\d{1,6}$", description="Id of an uploaded picture.", examples=["u1"]),
]


class UploadResponse(BaseModel):
    """One uploaded picture of a project."""

    id: str = Field(description="Id. Write `@<id>` in a chat message to mention the picture.")
    name: str = Field(description="File name that the user gave.")
    alt: str = Field(description="What the picture shows, written by the model.")
    mime: UploadMime = Field(description="Media type of the stored picture.")
    width: int = Field(description="Width in pixels.")
    height: int = Field(description="Height in pixels.")
    url: str = Field(description="Where to get the picture.")

    @classmethod
    def from_manifest(cls, manifest: UploadManifest, *, project_id: str) -> Self:
        return cls(
            id=manifest.id,
            name=manifest.name,
            alt=manifest.alt,
            mime=manifest.mime,
            width=manifest.width,
            height=manifest.height,
            url=CONTENT_URL.format(project_id=project_id, upload_id=manifest.id),
        )
