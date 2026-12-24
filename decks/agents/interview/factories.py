from pydantic_ai import Agent, FunctionToolset, RunContext, ToolOutput
from pydantic_ai.models import Model

from decks.agents.capabilities import TURN_CAPABILITIES
from decks.agents.context import ProjectContext
from decks.agents.interview.prompts import InterviewPrompts
from decks.agents.interview.services.advisor import PlanAdvisor
from decks.agents.interview.tools import INTERVIEW_TOOLS, ask_user_question
from decks.agents.models import Question
from decks.agents.upload.prompts import UploadPrompts

INTERRUPTED_CALLS = (
    "A tool call that was interrupted can have saved its change. Trust the current plan state."
)


def build_interview_agent(model: Model) -> Agent[ProjectContext, str | Question]:
    prompts = InterviewPrompts()

    async def instructions(ctx: RunContext[ProjectContext]) -> str:
        repos = ctx.deps.repos
        plan = await repos.plan.get()
        phase = plan.phase(await repos.project.phase())
        state = PlanAdvisor().view(plan, phase).model_dump_json(indent=2)
        uploads = UploadPrompts().listing(await repos.assets.uploads())
        return prompts.interview(state=state, uploads=uploads)

    return Agent(
        model,
        name="interview",
        deps_type=ProjectContext,
        instructions=[instructions, INTERRUPTED_CALLS],
        output_type=[str, ToolOutput(ask_user_question, name="ask_user_question", strict=True)],
        # One at a time: two edits of the plan at once would lose one change.
        toolsets=[FunctionToolset(INTERVIEW_TOOLS, sequential=True, strict=True)],
        capabilities=TURN_CAPABILITIES,
    )
