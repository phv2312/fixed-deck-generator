from pydantic import BaseModel

from decks.agents.context import ProjectContext
from decks.agents.engine import Tool, ToolInvocation
from decks.agents.interview.models import PlanView
from decks.agents.interview.services.advisor import PlanAdvisor
from decks.agents.interview.services.interview import InterviewService
from decks.agents.models import Question, QuestionEvent
from decks.models.plan import ContentBlock, Plan, PlannedSlideInput, PlannedSlidePatch


class AskUserQuestionArgs(BaseModel):
    question: str
    options: list[str] | None = None
    allow_multiple: bool = False
    free_text: bool = True


class SetMetaArgs(BaseModel):
    keys: list[str]
    values: list[str]


class RemoveMetaArgs(BaseModel):
    key: str


class AddPlanSlideArgs(BaseModel):
    purpose: str
    title: str
    content: ContentBlock
    after_id: str | None = None


class AddPlanSlidesArgs(BaseModel):
    slides: list[PlannedSlideInput]
    after_id: str | None = None


class UpdatePlanSlideArgs(BaseModel):
    slide_id: str
    patch: PlannedSlidePatch


class RemovePlanSlideArgs(BaseModel):
    slide_id: str


class MovePlanSlideArgs(BaseModel):
    slide_id: str
    after_id: str | None = None


class NoArgs(BaseModel):
    pass


async def _view(context: ProjectContext, plan: Plan) -> PlanView:
    phase = plan.phase(await context.repos.project.phase())
    return PlanAdvisor().view(plan, phase)


async def ask_user_question(call: ToolInvocation[ProjectContext], args: AskUserQuestionArgs) -> str:
    """Ask the user one question and end the turn. Offer options when the answers are few."""
    asked = Question(
        question=args.question,
        options=args.options,
        allow_multiple=args.allow_multiple,
        free_text=args.free_text,
    )
    await call.context.sink.emit(QuestionEvent(**asked.model_dump()))
    return asked.model_dump_json()


async def set_meta(call: ToolInvocation[ProjectContext], args: SetMetaArgs) -> str:
    """Set plan facts. `keys[i]` gets `values[i]`; the lists have equal length.

    The key `theme` accepts green or orange. Set every known fact in one call.
    """
    service = InterviewService.from_context(call.context)
    view = await _view(call.context, await service.set_metas(args.keys, args.values))
    return view.meta_view.model_dump_json()


async def remove_meta(call: ToolInvocation[ProjectContext], args: RemoveMetaArgs) -> str:
    """Remove one plan fact."""
    service = InterviewService.from_context(call.context)
    view = await _view(call.context, await service.remove_meta(args.key))
    return view.meta_view.model_dump_json()


async def add_plan_slide(call: ToolInvocation[ProjectContext], args: AddPlanSlideArgs) -> str:
    """Add one slide after `after_id`, or at the end. Prefer add_plan_slides for a draft."""
    service = InterviewService.from_context(call.context)
    slide, plan = await service.add_slide(
        after_id=args.after_id, purpose=args.purpose, title=args.title, content=args.content
    )
    view = await _view(call.context, plan)
    return view.slide_view(slide.id).model_dump_json()


async def add_plan_slides(call: ToolInvocation[ProjectContext], args: AddPlanSlidesArgs) -> str:
    """Add many slides in order after `after_id`, or at the end, in one call.

    Set content.image to an uploaded picture path, such as assets/u1.png, for a slide that
    shows that picture.
    """
    service = InterviewService.from_context(call.context)
    view = await _view(call.context, await service.add_slides(args.slides, after_id=args.after_id))
    return view.order_view.model_dump_json()


async def update_plan_slide(call: ToolInvocation[ProjectContext], args: UpdatePlanSlideArgs) -> str:
    """Change fields of a plan slide. Fields left empty stay as they are."""
    service = InterviewService.from_context(call.context)
    slide, plan = await service.update_slide(args.slide_id, args.patch)
    view = await _view(call.context, plan)
    return view.slide_view(slide.id).model_dump_json()


async def remove_plan_slide(call: ToolInvocation[ProjectContext], args: RemovePlanSlideArgs) -> str:
    """Remove a slide from the plan."""
    service = InterviewService.from_context(call.context)
    view = await _view(call.context, await service.remove_slide(args.slide_id))
    return view.order_view.model_dump_json()


async def move_plan_slide(call: ToolInvocation[ProjectContext], args: MovePlanSlideArgs) -> str:
    """Move a slide after `after_id`, or to the start when `after_id` is empty."""
    service = InterviewService.from_context(call.context)
    view = await _view(call.context, await service.move_slide(args.slide_id, args.after_id))
    return view.order_view.model_dump_json()


async def final_check(call: ToolInvocation[ProjectContext], args: NoArgs) -> str:
    """Check the whole plan. It lists issues with the slide to change and the fix."""
    advisor = PlanAdvisor()
    plan = await call.context.repos.plan.get()
    return advisor.final_check(plan, call.context.count_plan_check()).model_dump_json()


ASK_USER_QUESTION = Tool[ProjectContext].of(AskUserQuestionArgs, ask_user_question)
INTERVIEW_TOOLS = (
    ASK_USER_QUESTION,
    Tool[ProjectContext].of(SetMetaArgs, set_meta),
    Tool[ProjectContext].of(RemoveMetaArgs, remove_meta),
    Tool[ProjectContext].of(AddPlanSlideArgs, add_plan_slide),
    Tool[ProjectContext].of(AddPlanSlidesArgs, add_plan_slides),
    Tool[ProjectContext].of(UpdatePlanSlideArgs, update_plan_slide),
    Tool[ProjectContext].of(RemovePlanSlideArgs, remove_plan_slide),
    Tool[ProjectContext].of(MovePlanSlideArgs, move_plan_slide),
    Tool[ProjectContext].of(NoArgs, final_check),
)
