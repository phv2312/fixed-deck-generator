from typing import ClassVar

from decks.api.openapi import RouteDoc


class DeckDocs:
    READ: ClassVar[RouteDoc] = RouteDoc(
        "Read the deck",
        "Return the revision, the theme and the id of each slide, in order. The HTML of a slide "
        "has its own endpoint.",
    )
    SLIDE_HTML: ClassVar[RouteDoc] = RouteDoc(
        "Read a slide as HTML",
        "Return a self-contained HTML page that shows one slide of the built deck. The page is "
        "1280 by 720 units, so it fits in an `iframe` that scales it. The response has an `ETag` "
        "made of the deck revision and the slide position. Send it back in `If-None-Match` and "
        "the server answers 304 without a body when the deck has not changed. The `rev` query "
        "parameter only keeps the URL of a changed deck new; the server does not read it.",
    )
    PREVIEW: ClassVar[RouteDoc] = RouteDoc(
        "Show a slide that is not saved",
        "Send the HTML of one slide, for example from a `slide_ready` event, and get the same "
        "self-contained page as the slide endpoint, in the theme of the plan. The server saves "
        "nothing and the call needs no deck. A chat turn in progress does not block it. The "
        "server refuses a page with no section.",
    )
    SAVE: ClassVar[RouteDoc] = RouteDoc(
        "Save a slide",
        "Replace the HTML of one slide. The server refuses a page with no "
        "section. A chat turn in progress blocks the edit.",
    )
    ADD: ClassVar[RouteDoc] = RouteDoc(
        "Add a slide",
        "Add a slide at `index`: a plain one, a copy of the slide before it, or one that the AI "
        "writes from an instruction. The plan gets a matching slide. A chat turn in progress "
        "blocks the change. The AI mode uses model tokens.",
    )
    REMOVE: ClassVar[RouteDoc] = RouteDoc(
        "Delete a slide",
        "Remove a slide from the built deck and the plan. It cannot be undone. The only slide "
        "of a deck cannot be removed.",
    )
    MOVE: ClassVar[RouteDoc] = RouteDoc(
        "Move a slide",
        "Move a slide to the position `to`. The plan follows the deck.",
    )
    AI_EDIT: ClassVar[RouteDoc] = RouteDoc(
        "Change an element with the AI",
        "Send the HTML of one element and an instruction. The answer is the new HTML of the "
        "element. The server saves nothing: the client puts "
        "the element back into the slide and saves the slide. The call uses model tokens.",
    )
