from typing import ClassVar

from decks.api.openapi import RouteDoc


class MemoryDocs:
    READ: ClassVar[RouteDoc] = RouteDoc(
        "Read the directives", "Return what the project keeps for the assistant."
    )
    DIRECTIVES: ClassVar[RouteDoc] = RouteDoc(
        "Set the standing directives",
        "Replace the rules that hold for every slide. Each slide that is written or reviewed "
        "from now on gets them. No slide is written again.",
    )
