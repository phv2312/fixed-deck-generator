from agents import (
    FunctionTool,
    FunctionToolResult,
    RunContextWrapper,
    ToolsToFinalOutputResult,
    function_tool,
)

from decks.agents.context import ProjectContext
from decks.agents.tool_errors import tool_error
from decks.agents.tool_outputs import parse_output
from decks.visuals.models import VisualKind, VisualResult

SAVE_TOOL = "save_visual"


def stop_when_saved(
    _: RunContextWrapper[ProjectContext], results: list[FunctionToolResult]
) -> ToolsToFinalOutputResult:
    for result in results:
        if result.tool.name != SAVE_TOOL:
            continue
        saved = parse_output(result.output, VisualResult)
        if saved is not None and saved.ok:
            return ToolsToFinalOutputResult(is_final_output=True, final_output=result.output)
    return ToolsToFinalOutputResult(is_final_output=False)


def make_save_tool(kind: VisualKind) -> FunctionTool:
    # `function_tool` finds the context parameter from the annotation; a `type` alias hides it.
    @function_tool(name_override=SAVE_TOOL, failure_error_function=tool_error)
    async def save_visual(
        ctx: RunContextWrapper[ProjectContext],
        svg: str,
        alt: str,
    ) -> str:
        """Check and save the SVG. It returns issues to fix, or the path of the saved picture.

        Pass a short `alt` text that says what the picture shows.
        """
        theme = (await ctx.context.repos.plan.get()).effective_theme
        return (await ctx.context.visuals.save(kind, alt, svg, theme)).model_dump_json()

    return save_visual
