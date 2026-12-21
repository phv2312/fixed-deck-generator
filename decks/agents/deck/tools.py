from typing import Annotated

from agents import RunContextWrapper, function_tool
from pydantic import BaseModel, Field

from decks.agents.context import ProjectContext
from decks.agents.deck.models import CheckReport
from decks.agents.deck.services.generator import DeckGenerator
from decks.agents.exceptions import DeckJobsMissingError
from decks.agents.models import SlideIssue
from decks.agents.tool_errors import tool_error
from decks.models.plan import PlannedSlideInput
from decks.repos.exceptions import SlideNotFoundError
from decks.slides.models import SlideHtml


class RunStartedReport(BaseModel):
    """What generate_deck returns: the run goes on after the turn."""

    run_id: str
    status: str = "started"


class SlideView(BaseModel):
    """What read_slide returns: the id and the HTML of one slide."""

    slide_id: str
    html: str


# `function_tool` finds the context parameter from the annotation; a `type` alias hides it.
@function_tool(failure_error_function=tool_error)
async def generate_deck(ctx: RunContextWrapper[ProjectContext]) -> str:
    """Start to write every slide of the plan. It draws all slides again in the background."""
    context = ctx.context
    if context.jobs is None:
        raise DeckJobsMissingError
    await context.ensure_budget()
    run_id = await context.jobs.start(context.repos.project_id)
    return RunStartedReport(run_id=run_id).model_dump_json()


@function_tool(failure_error_function=tool_error)
async def rewrite_slide(
    ctx: RunContextWrapper[ProjectContext], slide_id: str, instruction: str
) -> str:
    """Write one slide again with the instruction. The rest of the deck stays as it is."""
    context = ctx.context
    async with context.edit_lock:
        await context.ensure_budget()
        generator = DeckGenerator.from_context(context)
        report = await generator.rewrite(await context.repos.plan.get(), slide_id, instruction)
        return report.model_dump_json()


@function_tool(failure_error_function=tool_error)
async def add_slides(
    ctx: RunContextWrapper[ProjectContext],
    slides: Annotated[list[PlannedSlideInput], Field(min_length=1)],
    after_id: str | None = None,
) -> str:
    """Write new slides after `after_id`, or at the end, and add them to the plan and the deck.

    It calls the writer model for each new slide. Call it only after the user agreed to the
    slides. The other slides stay as they are.
    """
    context = ctx.context
    async with context.edit_lock:
        await context.ensure_budget()
        report = await DeckGenerator.from_context(context).add_slides(slides, after_id)
        return report.model_dump_json()


@function_tool(failure_error_function=tool_error)
async def read_slide(ctx: RunContextWrapper[ProjectContext], slide_id: str) -> str:
    """Read the HTML of one slide."""
    slide = (await ctx.context.repos.deck.get()).slide(slide_id)
    if slide is None:
        raise SlideNotFoundError(slide_id)
    return SlideView(slide_id=slide.id, html=slide.html).model_dump_json()


@function_tool(failure_error_function=tool_error)
async def check_deck(ctx: RunContextWrapper[ProjectContext], slide_id: str | None = None) -> str:
    """Check the deck, or one slide, for layout problems. It reports; it never changes a slide."""
    context = ctx.context
    deck = await context.repos.deck.get()
    slides = deck.slides
    if slide_id is not None:
        slide = deck.slide(slide_id)
        if slide is None:
            raise SlideNotFoundError(slide_id)
        slides = [slide]
    sections = [SlideHtml(text=s.html) for s in slides]
    checks = await context.writer.checker.check_all(sections, deck.theme)
    issues = [
        SlideIssue.of(s.id, i) for s, found in zip(slides, checks, strict=True) for i in found
    ]
    return CheckReport.of(issues).model_dump_json()


DECK_TOOLS = [generate_deck, rewrite_slide, add_slides, read_slide, check_deck]
