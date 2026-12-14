from typing import ClassVar

from decks.api.openapi import RouteDoc


class UsageDocs:
    READ: ClassVar[RouteDoc] = RouteDoc(
        "Read the token usage",
        "Return the tokens that the project used and its budget. The tokens come from the chat, "
        "the build of the deck, the AI edit of an element, and the description of a picture. "
        "A project at its budget cannot start a chat turn or an AI edit. A build stops, and an "
        "upload keeps the file name as the description.",
    )
    UPDATE_BUDGET: ClassVar[RouteDoc] = RouteDoc(
        "Change the token budget",
        "Set the most tokens that the project may use. A budget below the tokens that are "
        "used blocks the project at once. A running chat turn, upload or AI edit blocks the "
        "change.",
    )
