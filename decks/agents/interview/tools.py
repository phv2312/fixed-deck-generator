from pydantic_ai import RunContext

from decks.agents.context import ProjectContext
from decks.agents.events import PlanChanged
from decks.agents.interview.services.interview import InterviewService
from decks.agents.models import Question
from decks.models.plan import PlannedSlideInput, PlannedSlidePatch
from decks.models.theme import ThemeName


# The output tool of the agent: a call that works ends the turn.
def ask_user_question(ctx: RunContext[ProjectContext], args: Question) -> Question:
    """Ask the user one question and end the turn. Offer options when the answers are few."""
    return args


async def set_meta(
    ctx: RunContext[ProjectContext], audience: str | None = None, theme: ThemeName | None = None
) -> str:
    """Set who the deck is for and its colors. A field left empty stays as it is."""
    service = InterviewService.from_context(ctx.deps)
    plan = await service.set_meta(audience=audience, theme=theme)
    await ctx.emit(PlanChanged.of(plan))
    return f"saved; missing: {', '.join(plan.missing) or 'nothing'}"


async def add_plan_slides(
    ctx: RunContext[ProjectContext], slides: list[PlannedSlideInput], after_id: str | None = None
) -> str:
    """Add slides in order after `after_id`, or at the end, in one call.

    Set content.image to an uploaded picture path, such as assets/u1.png, for a slide that
    shows that picture.
    """
    service = InterviewService.from_context(ctx.deps)
    ids, plan = await service.add_slides(slides, after_id=after_id)
    await ctx.emit(PlanChanged.of(plan))
    return f"added {', '.join(ids)}"


async def update_plan_slide(
    ctx: RunContext[ProjectContext], slide_id: str, patch: PlannedSlidePatch
) -> str:
    """Change fields of a plan slide. Fields left empty stay as they are."""
    service = InterviewService.from_context(ctx.deps)
    await ctx.emit(PlanChanged.of(await service.update_slide(slide_id, patch)))
    return f"updated {slide_id}"


async def remove_plan_slide(ctx: RunContext[ProjectContext], slide_id: str) -> str:
    """Remove a slide from the plan."""
    service = InterviewService.from_context(ctx.deps)
    await ctx.emit(PlanChanged.of(await service.remove_slide(slide_id)))
    return f"removed {slide_id}"


async def move_plan_slide(
    ctx: RunContext[ProjectContext], slide_id: str, after_id: str | None = None
) -> str:
    """Move a slide after `after_id`, or to the start when `after_id` is empty."""
    service = InterviewService.from_context(ctx.deps)
    plan = await service.move_slide(slide_id, after_id)
    await ctx.emit(PlanChanged.of(plan))
    return f"order: {', '.join(s.id for s in plan.slides)}"


INTERVIEW_TOOLS = (
    set_meta,
    add_plan_slides,
    update_plan_slide,
    remove_plan_slide,
    move_plan_slide,
)
