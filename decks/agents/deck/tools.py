from agents import RunContextWrapper, function_tool

from decks.agents.context import ProjectContext
from decks.agents.deck.models import CheckReport
from decks.agents.deck.services.generator import DeckGenerator
from decks.agents.services.checker import DeckChecker
from decks.agents.services.deck_editor import DeckEditor
from decks.agents.services.models import StylePatch
from decks.agents.tool_errors import tool_error
from decks.repos.exceptions import SlideNotFoundError


# `function_tool` finds the context parameter from the annotation; a `type` alias hides it.
@function_tool(failure_error_function=tool_error)
async def generate_deck(ctx: RunContextWrapper[ProjectContext]) -> str:
    """Build every slide of the plan."""
    context = ctx.context
    await context.ensure_budget()
    context.reset_repairs()
    report = await DeckGenerator.from_context(context).generate(await context.repos.plan.get())
    return report.model_dump_json()


@function_tool(failure_error_function=tool_error)
async def check_deck(ctx: RunContextWrapper[ProjectContext], slide_id: str | None = None) -> str:
    """Check the deck, or one slide, for layout problems. It reports; it never fails."""
    repos = ctx.context.repos
    deck = await repos.deck.get()
    issues = DeckChecker().check_deck(deck, await repos.plan.get())
    if slide_id is not None:
        if deck.index_of(slide_id) is None:
            raise SlideNotFoundError(slide_id)
        issues = [i for i in issues if i.slide_id == slide_id]
    return CheckReport.of(issues, ctx.context.repairs_remaining).model_dump_json()


@function_tool(failure_error_function=tool_error)
async def fix_slide(
    ctx: RunContextWrapper[ProjectContext], slide_id: str, instructions: str
) -> str:
    """Rebuild one slide with the given instructions. It uses one repair."""
    context = ctx.context
    async with context.edit_lock:
        await context.ensure_budget()
        left = context.use_repair()
        generator = DeckGenerator.from_context(context)
        issues = await generator.fix_slide(await context.repos.plan.get(), slide_id, instructions)
        return CheckReport.of(issues, left).model_dump_json()


@function_tool(failure_error_function=tool_error)
async def read_slide(ctx: RunContextWrapper[ProjectContext], slide_id: str) -> str:
    """Read a short view of the elements of one slide."""
    editor = DeckEditor.from_context(ctx.context)
    return (await editor.read_slide(slide_id)).model_dump_json()


@function_tool(failure_error_function=tool_error)
async def update_element(
    ctx: RunContextWrapper[ProjectContext], slide_id: str, element_id: str, patch: StylePatch
) -> str:
    """Change the style of one element: font, colour, bold, italic, underline, fill."""
    async with ctx.context.edit_lock:
        editor = DeckEditor.from_context(ctx.context)
        change = await editor.update_element(slide_id, element_id, patch)
        return change.summary.model_dump_json(exclude_none=True)


@function_tool(failure_error_function=tool_error)
async def set_text(
    ctx: RunContextWrapper[ProjectContext],
    slide_id: str,
    element_id: str,
    text: str,
    *,
    autofit: bool = True,
) -> str:
    """Replace the text of one element. With autofit the font shrinks until the text fits."""
    async with ctx.context.edit_lock:
        editor = DeckEditor.from_context(ctx.context)
        change = await editor.set_text(slide_id, element_id, text, autofit=autofit)
        return change.summary.model_dump_json(exclude_none=True)


@function_tool(failure_error_function=tool_error)
async def set_table(
    ctx: RunContextWrapper[ProjectContext],
    slide_id: str,
    element_id: str,
    rows: list[list[str]],
) -> str:
    """Replace all rows of a table. Add or remove a row or a column by sending the new rows.

    Read the slide first: the table text lists every row. Send every row again, the header
    first, with the same number of cells in each row.
    """
    async with ctx.context.edit_lock:
        editor = DeckEditor.from_context(ctx.context)
        change = await editor.set_table(slide_id, element_id, rows)
        return change.summary.model_dump_json(exclude_none=True)


DECK_TOOLS = [generate_deck, check_deck, fix_slide, read_slide, update_element, set_text, set_table]
