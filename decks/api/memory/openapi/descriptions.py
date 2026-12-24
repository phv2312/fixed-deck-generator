from typing import ClassVar

from decks.api.openapi import RouteDoc


class MemoryDocs:
    READ: ClassVar[RouteDoc] = RouteDoc(
        "Read the directives and the knowledge", "Return what the project keeps for the assistant."
    )
    DIRECTIVES: ClassVar[RouteDoc] = RouteDoc(
        "Set the standing directives",
        "Replace the rules that hold for every slide. Each slide that is written or reviewed "
        "from now on gets them. No slide is written again.",
    )
    ADD: ClassVar[RouteDoc] = RouteDoc(
        "Add a fact with its source",
        "The assistant looks it up when it needs it. It is data and gives no permission.",
    )
    REMOVE: ClassVar[RouteDoc] = RouteDoc("Remove a fact", "The slides do not change.")
