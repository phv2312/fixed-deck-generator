from pydantic_ai import RunContext

from decks.agents.context import ProjectContext
from decks.agents.events import PlanChanged
from decks.agents.interview.models import PlanView
from decks.agents.interview.services.advisor import PlanAdvisor
from decks.agents.interview.services.interview import InterviewService
from decks.agents.models import Question
from decks.models.plan import ContentBlock, Plan, PlannedSlideInput, PlannedSlidePatch


async def _view(context: ProjectContext, plan: Plan) -> PlanView:
    phase = plan.phase(await context.repos.project.phase())
    return PlanAdvisor().view(plan, phase)


async def _changed(ctx: RunContext[ProjectContext], plan: Plan) -> PlanView:
    """Tell the client that the plan changed, and return what the model sees of it."""
    await ctx.emit(PlanChanged.of(plan))
    return await _view(ctx.deps, plan)


# The output tool of the agent: a call that works ends the turn.
def ask_user_question(ctx: RunContext[ProjectContext], args: Question) -> Question:
    """Ask the user one question and end the turn. Offer options when the answers are few."""
    return args


async def set_meta(ctx: RunContext[ProjectContext], keys: list[str], values: list[str]) -> str:
    """Set plan facts. `keys[i]` gets `values[i]`; the lists have equal length.

    The key `theme` accepts green or orange. Set every known fact in one call.
    """
    service = InterviewService.from_context(ctx.deps)
    view = await _changed(ctx, await service.set_metas(keys, values))
    return view.meta_view.model_dump_json()


async def remove_meta(ctx: RunContext[ProjectContext], key: str) -> str:
    """Remove one plan fact."""
    service = InterviewService.from_context(ctx.deps)
    view = await _changed(ctx, await service.remove_meta(key))
    return view.meta_view.model_dump_json()


async def add_plan_slide(
    ctx: RunContext[ProjectContext],
    purpose: str,
    title: str,
    content: ContentBlock,
    after_id: str | None = None,
) -> str:
    """Add one slide after `after_id`, or at the end. Prefer add_plan_slides for a draft."""
    service = InterviewService.from_context(ctx.deps)
    slide, plan = await service.add_slide(
        after_id=after_id, purpose=purpose, title=title, content=content
    )
    view = await _changed(ctx, plan)
    return view.slide_view(slide.id).model_dump_json()


async def add_plan_slides(
    ctx: RunContext[ProjectContext], slides: list[PlannedSlideInput], after_id: str | None = None
) -> str:
    """Add many slides in order after `after_id`, or at the end, in one call.

    Set content.image to an uploaded picture path, such as assets/u1.png, for a slide that
    shows that picture.
    """
    service = InterviewService.from_context(ctx.deps)
    view = await _changed(ctx, await service.add_slides(slides, after_id=after_id))
    return view.order_view.model_dump_json()


async def update_plan_slide(
    ctx: RunContext[ProjectContext], slide_id: str, patch: PlannedSlidePatch
) -> str:
    """Change fields of a plan slide. Fields left empty stay as they are."""
    service = InterviewService.from_context(ctx.deps)
    slide, plan = await service.update_slide(slide_id, patch)
    view = await _changed(ctx, plan)
    return view.slide_view(slide.id).model_dump_json()


async def remove_plan_slide(ctx: RunContext[ProjectContext], slide_id: str) -> str:
    """Remove a slide from the plan."""
    service = InterviewService.from_context(ctx.deps)
    view = await _changed(ctx, await service.remove_slide(slide_id))
    return view.order_view.model_dump_json()


async def move_plan_slide(
    ctx: RunContext[ProjectContext], slide_id: str, after_id: str | None = None
) -> str:
    """Move a slide after `after_id`, or to the start when `after_id` is empty."""
    service = InterviewService.from_context(ctx.deps)
    view = await _changed(ctx, await service.move_slide(slide_id, after_id))
    return view.order_view.model_dump_json()


async def final_check(ctx: RunContext[ProjectContext]) -> str:
    """Check the whole plan. It lists issues with the slide to change and the fix."""
    advisor = PlanAdvisor()
    plan = await ctx.deps.repos.plan.get()
    return advisor.final_check(plan, ctx.deps.count_plan_check()).model_dump_json()


INTERVIEW_TOOLS = (
    set_meta,
    remove_meta,
    add_plan_slide,
    add_plan_slides,
    update_plan_slide,
    remove_plan_slide,
    move_plan_slide,
    final_check,
)
