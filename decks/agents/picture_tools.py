from agents import RunContextWrapper, function_tool

from decks.agents.context import ProjectContext
from decks.agents.services.slide_pictures import SlidePictures
from decks.agents.tool_errors import tool_error


# `function_tool` finds the context parameter from the annotation; a `type` alias hides it.
@function_tool(failure_error_function=tool_error)
async def set_slide_image(
    ctx: RunContextWrapper[ProjectContext], slide_id: str, image: str, kind: str | None = None
) -> str:
    """Put a picture on one plan slide and keep its other content.

    `image` is the path of a picture of this project, such as assets/u1.jpg. Give `kind` only
    when the slide needs another kind to show a picture. It does not rebuild a built deck.
    """
    draft = await SlidePictures.from_context(ctx.context).set(slide_id, image, kind=kind)
    return draft.model_dump_json(include={"id", "kind", "title"})
