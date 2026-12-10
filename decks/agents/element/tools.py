from agents import FunctionToolResult, RunContextWrapper, ToolsToFinalOutputResult, function_tool
from pydantic import BaseModel, Field

from decks.agents.element.context import ElementContext
from decks.agents.services.models import EditSummary
from decks.agents.tool_errors import tool_error
from decks.agents.tool_outputs import parse_output
from decks.models.chart import ChartSpec, ChartType
from decks.models.elements import ImageSource
from decks.visuals.models import VisualKind, VisualResult

SET_CHART, SAVE_IMAGE = "set_chart", "save_image"


class ChartSeries(BaseModel):
    """One series of a chart."""

    name: str
    values: list[float] = Field(description="One value per category.")


@function_tool(failure_error_function=tool_error)
async def read_table(ctx: RunContextWrapper[ElementContext]) -> str:
    """Read the rows of the table and its highlight."""
    return (
        await ctx.context.editor.read_table(ctx.context.slide_id, ctx.context.element_id)
    ).model_dump_json()


@function_tool(failure_error_function=tool_error)
async def insert_row(ctx: RunContextWrapper[ElementContext], index: int, cells: list[str]) -> str:
    """Insert a row before row `index`. Row 0 is the header. `cells` has one text per column."""
    c = ctx.context
    change = await c.editor.insert_row(c.slide_id, c.element_id, index, cells)
    return change.summary.model_dump_json(exclude_none=True)


@function_tool(failure_error_function=tool_error)
async def delete_row(ctx: RunContextWrapper[ElementContext], index: int) -> str:
    """Delete row `index`. Row 0 is the header. The header cannot be deleted."""
    c = ctx.context
    change = await c.editor.delete_row(c.slide_id, c.element_id, index)
    return change.summary.model_dump_json(exclude_none=True)


@function_tool(failure_error_function=tool_error)
async def update_cell(ctx: RunContextWrapper[ElementContext], row: int, col: int, text: str) -> str:
    """Replace the text of one cell. `row` counts the header as row 0."""
    c = ctx.context
    change = await c.editor.update_cell(c.slide_id, c.element_id, row, col, text)
    return change.summary.model_dump_json(exclude_none=True)


@function_tool(failure_error_function=tool_error)
async def set_table(ctx: RunContextWrapper[ElementContext], rows: list[list[str]]) -> str:
    """Replace all rows. Use it for many cells, or to add or remove a column.

    Send every row again, the header first, with the same number of cells in each row. It
    clears the highlight, so use insert_row, delete_row or update_cell for a small change.
    """
    c = ctx.context
    change = await c.editor.set_table(c.slide_id, c.element_id, rows)
    return change.summary.model_dump_json(exclude_none=True)


@function_tool(failure_error_function=tool_error)
async def read_chart(ctx: RunContextWrapper[ElementContext]) -> str:
    """Read the type, the categories and the series of the chart."""
    return (
        await ctx.context.editor.read_chart(ctx.context.slide_id, ctx.context.element_id)
    ).model_dump_json()


@function_tool(name_override=SET_CHART, failure_error_function=tool_error)
async def set_chart(
    ctx: RunContextWrapper[ElementContext],
    type: ChartType,
    categories: list[str],
    series: list[ChartSeries],
    unit: str | None = None,
    *,
    labels: bool = True,
    highlight: int | None = None,
    centre: str | None = None,
    totals: list[int] | None = None,
) -> str:
    """Replace the chart. Send everything: the chart is made again from these values."""
    spec = ChartSpec(
        type=type,
        categories=categories,
        series={s.name: s.values for s in series},
        unit=unit,
        labels=labels,
        highlight=highlight,
        centre=centre,
        totals=totals,
    )
    c = ctx.context
    change = await c.editor.set_chart(c.slide_id, c.element_id, spec)
    return change.summary.model_dump_json(exclude_none=True)


@function_tool(name_override=SAVE_IMAGE, failure_error_function=tool_error)
async def save_image(ctx: RunContextWrapper[ElementContext], svg: str, alt: str) -> str:
    """Check and save the new SVG. It returns issues to fix, or saves it as the new picture."""
    c = ctx.context
    manifest = await c.assets.manifest(c.parent_visual or "")
    kind: VisualKind = manifest.kind if manifest is not None else "diagram"
    result = await c.visuals.save(kind, alt, svg, c.theme, parent=c.parent_visual)
    if result.ok and result.id and result.path:
        await c.editor.set_image(
            c.slide_id, c.element_id, result.path, ImageSource(kind="visual", id=result.id)
        )
    return result.model_dump_json()


def stop_when_saved(
    _: RunContextWrapper[ElementContext], results: list[FunctionToolResult]
) -> ToolsToFinalOutputResult:
    for result in results:
        if result.tool.name == SET_CHART:
            saved = parse_output(result.output, EditSummary) is not None
        elif result.tool.name == SAVE_IMAGE:
            image = parse_output(result.output, VisualResult)
            saved = image is not None and image.ok
        else:
            continue
        if saved:
            return ToolsToFinalOutputResult(is_final_output=True, final_output="saved")
    return ToolsToFinalOutputResult(is_final_output=False)


TABLE_TOOLS = [read_table, insert_row, delete_row, update_cell, set_table]
CHART_TOOLS = [read_chart, set_chart]
IMAGE_TOOLS = [save_image]
