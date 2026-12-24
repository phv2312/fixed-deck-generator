from typing import ClassVar

from decks.api.openapi import RouteDoc


class RunDocs:
    READ: ClassVar[RouteDoc] = RouteDoc(
        "Read the writers",
        "Return how many writers run and the slides of the plan. Writers go on in the background: "
        "read again while `running` is above 0.",
    )
    CANCEL: ClassVar[RouteDoc] = RouteDoc(
        "Cancel the writers",
        "Stop the writers of the project and their model calls. The written slides stay.",
    )
