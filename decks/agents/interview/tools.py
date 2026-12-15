from agents import RunContextWrapper, function_tool

from decks.agents.context import ProjectContext
from decks.agents.interview.models import PlanView
from decks.agents.interview.services.advisor import PlanAdvisor
from decks.agents.interview.services.interview import InterviewService
from decks.agents.models import Question, QuestionEvent
from decks.agents.tool_errors import tool_error
from decks.models.plan import ContentBlock, Plan, PlannedSlideInput, PlannedSlidePatch


async def _view(ctx: RunContextWrapper[ProjectContext], plan: Plan) -> PlanView:
    phase = plan.phase(await ctx.context.repos.project.phase())
    return PlanAdvisor().view(plan, phase)


# `function_tool` finds the context parameter from the annotation; a `type` alias hides it.
@function_tool(failure_error_function=tool_error)
async def ask_user_question(
    ctx: RunContextWrapper[ProjectContext],
    question: str,
    options: list[str] | None = None,
    *,
    allow_multiple: bool = False,
    free_text: bool = True,
) -> str:
    """Ask the user one question and end the turn. Offer options when the answers are few."""
    asked = Question(
        question=question, options=options, allow_multiple=allow_multiple, free_text=free_text
    )
    await ctx.context.sink.emit(QuestionEvent(**asked.model_dump()))
    return asked.model_dump_json()


@function_tool(failure_error_function=tool_error)
async def set_meta(
    ctx: RunContextWrapper[ProjectContext], keys: list[str], values: list[str]
) -> str:
    """Set plan facts. `keys[i]` gets `values[i]`; the lists have equal length.

    The key `theme` accepts green or orange. Set every known fact in one call.
    """
    service = InterviewService.from_context(ctx.context)
    view = await _view(ctx, await service.set_metas(keys, values))
    return view.meta_view.model_dump_json()


@function_tool(failure_error_function=tool_error)
async def remove_meta(ctx: RunContextWrapper[ProjectContext], key: str) -> str:
    """Remove one plan fact."""
    service = InterviewService.from_context(ctx.context)
    view = await _view(ctx, await service.remove_meta(key))
    return view.meta_view.model_dump_json()


@function_tool(failure_error_function=tool_error)
async def add_plan_slide(
    ctx: RunContextWrapper[ProjectContext],
    purpose: str,
    title: str,
    content: ContentBlock,
    kind: str,
    after_id: str | None = None,
) -> str:
    """Add one slide after `after_id`, or at the end. Prefer add_plan_slides for a draft.

    `kind` is a free-text hint of the layout, such as cover, closing, comparison or flow.
    """
    service = InterviewService.from_context(ctx.context)
    slide, plan = await service.add_slide(
        after_id=after_id, purpose=purpose, title=title, kind=kind, content=content
    )
    view = await _view(ctx, plan)
    return view.slide_view(slide.id).model_dump_json()


@function_tool(failure_error_function=tool_error)
async def add_plan_slides(
    ctx: RunContextWrapper[ProjectContext],
    slides: list[PlannedSlideInput],
    after_id: str | None = None,
) -> str:
    """Add many slides in order after `after_id`, or at the end, in one call.

    Set content.image to an uploaded picture path, such as assets/u1.png, for a slide that
    shows that picture.
    """
    service = InterviewService.from_context(ctx.context)
    view = await _view(ctx, await service.add_slides(slides, after_id=after_id))
    return view.order_view.model_dump_json()


@function_tool(failure_error_function=tool_error)
async def update_plan_slide(
    ctx: RunContextWrapper[ProjectContext], slide_id: str, patch: PlannedSlidePatch
) -> str:
    """Change fields of a plan slide. Fields left empty stay as they are."""
    service = InterviewService.from_context(ctx.context)
    slide, plan = await service.update_slide(slide_id, patch)
    view = await _view(ctx, plan)
    return view.slide_view(slide.id).model_dump_json()


@function_tool(failure_error_function=tool_error)
async def remove_plan_slide(ctx: RunContextWrapper[ProjectContext], slide_id: str) -> str:
    """Remove a slide from the plan."""
    service = InterviewService.from_context(ctx.context)
    view = await _view(ctx, await service.remove_slide(slide_id))
    return view.order_view.model_dump_json()


@function_tool(failure_error_function=tool_error)
async def move_plan_slide(
    ctx: RunContextWrapper[ProjectContext], slide_id: str, after_id: str | None = None
) -> str:
    """Move a slide after `after_id`, or to the start when `after_id` is empty."""
    service = InterviewService.from_context(ctx.context)
    view = await _view(ctx, await service.move_slide(slide_id, after_id))
    return view.order_view.model_dump_json()


@function_tool(failure_error_function=tool_error)
async def final_check(ctx: RunContextWrapper[ProjectContext]) -> str:
    """Check the whole plan. It lists issues with the slide to change and the fix."""
    advisor = PlanAdvisor()
    plan = await ctx.context.repos.plan.get()
    return advisor.final_check(plan, ctx.context.count_plan_check()).model_dump_json()


INTERVIEW_TOOLS = [
    ask_user_question,
    set_meta,
    remove_meta,
    add_plan_slide,
    add_plan_slides,
    update_plan_slide,
    remove_plan_slide,
    move_plan_slide,
    final_check,
]
