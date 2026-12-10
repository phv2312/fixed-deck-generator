from typing import ClassVar

from decks.api.openapi import RouteDoc


class UploadDocs:
    CREATE: ClassVar[RouteDoc] = RouteDoc(
        summary="Upload a picture",
        description=(
            "Send one PNG, JPEG or WebP file as `multipart/form-data` field `file`. The server "
            "rewrites it without metadata and asks the model to describe it."
        ),
    )
    LIST: ClassVar[RouteDoc] = RouteDoc(
        summary="List uploaded pictures",
        description="Return all pictures of the project, oldest first.",
    )
    CONTENT: ClassVar[RouteDoc] = RouteDoc(
        summary="Get an uploaded picture",
        description="Return the stored picture.",
    )
