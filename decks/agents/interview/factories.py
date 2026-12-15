from agents import Agent, RunContextWrapper, StopAtTools

from decks.agents.context import ProjectContext
from decks.agents.interview.prompts import InterviewPrompts
from decks.agents.interview.services.advisor import PlanAdvisor
from decks.agents.interview.tools import INTERVIEW_TOOLS, ask_user_question
from decks.agents.upload.prompts import UploadPrompts


def build_interview_agent() -> Agent[ProjectContext]:
    prompts = InterviewPrompts()

    async def instructions(ctx: RunContextWrapper[ProjectContext], _: Agent[ProjectContext]) -> str:
        repos = ctx.context.repos
        plan = await repos.plan.get()
        phase = plan.phase(await repos.project.phase())
        state = PlanAdvisor().view(plan, phase).model_dump_json(indent=2)
        uploads = UploadPrompts().listing(await repos.assets.uploads())
        return prompts.interview(state=state, uploads=uploads)

    return Agent[ProjectContext](
        name="interview",
        instructions=instructions,
        tools=[*INTERVIEW_TOOLS],
        tool_use_behavior=StopAtTools(stop_at_tool_names=[ask_user_question.name]),
    )
