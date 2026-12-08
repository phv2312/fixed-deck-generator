from typing import ClassVar

from decks.api.openapi import RouteDoc


class DeckDocs:
    """Swagger text of the deck endpoints."""

    READ: ClassVar[RouteDoc] = RouteDoc(
        "Read the deck",
        "Return every slide with its elements: id, type, box in canvas units, render order, "
        "the fields, and the names of the fields that an edit may change. Draw selection boxes "
        "from the box. The slide HTML of each element has the same id in `data-element-id`.",
    )
    SLIDE_HTML: ClassVar[RouteDoc] = RouteDoc(
        "Read a slide as HTML",
        "Return a self-contained HTML page that shows one slide of the built deck. The page "
        "scales to the width of its frame, so it fits in an `iframe`. The response has an "
        "`ETag` that is the `revision` of the slide in the deck response. Send it back in "
        "`If-None-Match` and the server answers 304 without a body when the slide has not "
        "changed. The `rev` query parameter only keeps the URL of a changed slide new; the "
        "server does not read it.",
    )
    ADD_SLIDE: ClassVar[RouteDoc] = RouteDoc(
        "Add a slide",
        "Add the sample slide of a template to the built deck, after `after_id` or at the end. "
        "The plan gets a slide with an empty content, and the project stays `generated`. No "
        "model runs. A chat turn in progress blocks the change.",
    )
    REMOVE_SLIDE: ClassVar[RouteDoc] = RouteDoc(
        "Delete a slide",
        "Remove a slide from the built deck and the plan, also when it was edited by hand. It "
        "cannot be undone. The only slide of a deck cannot be removed. The slide is named by "
        "its id, not by its position.",
    )
    UPDATE: ClassVar[RouteDoc] = RouteDoc(
        "Change an element",
        "Change fields of one element, such as its box, its text, or its style. The change is "
        "saved at once. A chat turn in progress blocks the edit. Editable fields by type: "
        "text: x, y, w, h, text, font_size, bold, italic, underline, color, font_family, align, "
        "valign, mono. shape: x, y, w, h, shape, fill, stroke, stroke_width, opacity, dash, "
        "radius. image: x, y, w, h, src, fit. table: x, y, w, h, rows, header, font_size. "
        "chart: x, y, w, h, spec (the whole chart: type, categories, series). An image source "
        "must be an http(s) URL or a data:image URI. A new `src` clears the `source` of the "
        "image.",
    )
    CREATE: ClassVar[RouteDoc] = RouteDoc(
        "Add an element",
        "Add a text, image, table, shape, or chart on top of a slide. Fields in `props` replace "
        "the defaults. An image needs `src`.",
    )
    DELETE: ClassVar[RouteDoc] = RouteDoc(
        "Delete an element",
        "Remove one element, also from inside a group.",
    )
    DUPLICATE: ClassVar[RouteDoc] = RouteDoc(
        "Duplicate an element",
        "Copy a top-level element. The copy sits 16 units down and to the right, above the "
        "original. A group cannot be duplicated.",
    )
    ORDER: ClassVar[RouteDoc] = RouteDoc(
        "Change the stacking order",
        "Move a top-level element one step up or down, or to the top or the bottom.",
    )
    AI_EDIT: ClassVar[RouteDoc] = RouteDoc(
        "Edit an element with AI",
        "Give one instruction, and a small agent changes the content of one table, chart, or "
        "picture that the visual agent drew. It sees that element only, and it never changes "
        "the box or the style. The call returns when the agent "
        "is done, which can take some seconds. A chat turn in progress blocks it. Another kind "
        "of element, or a picture of unknown source, gives 422.",
    )
