from typing import ClassVar

from decks.api.openapi import RouteDoc


class RunDocs:
    READ: ClassVar[RouteDoc] = RouteDoc(
        "Read the latest run",
        "Return the latest generation of the deck, or null. A run goes on in the background: "
        "read it again while its `status` is `running`.",
    )
    CANCEL: ClassVar[RouteDoc] = RouteDoc(
        "Cancel the run",
        "Stop the running generation and its model calls. A run that is not running stays as is.",
    )
    RETRY: ClassVar[RouteDoc] = RouteDoc(
        "Retry the held slides",
        "Write the held slides of the latest run again. The other slides stay as the deck has "
        "them. A run without held slides stays as is.",
    )
