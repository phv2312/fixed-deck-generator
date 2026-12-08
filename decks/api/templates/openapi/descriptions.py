from typing import ClassVar

from decks.api.openapi import RouteDoc


class TemplateDocs:
    """Swagger text of the template endpoints."""

    LIST: ClassVar[RouteDoc] = RouteDoc(
        summary="List slide templates",
        description="Return the sample slides, sorted by family and then by id.",
    )
    HTML: ClassVar[RouteDoc] = RouteDoc(
        summary="Preview a slide template",
        description=(
            "Return the sample slide as an HTML page in the given theme. The `ETag` follows the "
            "page, so an unchanged preview answers 304."
        ),
    )
