from agents import Agent, RunContextWrapper, StopAtTools

from decks.agents.context import ProjectContext
from decks.agents.interview.prompts import InterviewPrompts
from decks.agents.interview.services.advisor import PlanAdvisor
from decks.agents.interview.tools import INTERVIEW_TOOLS, ask_user_question
from decks.agents.picture_tools import set_slide_image
from decks.agents.upload.prompts import UploadPrompts
from decks.agents.visual.factories import (
    visual_tools,
)


def build_interview_agent(catalog_prompt: str) -> Agent[ProjectContext]:
    prompts = InterviewPrompts()

    async def instructions(ctx: RunContextWrapper[ProjectContext], _: Agent[ProjectContext]) -> str:
        repos = ctx.context.repos
        plan = await repos.plan.get()
        phase = plan.phase(await repos.project.phase())
        state = PlanAdvisor.from_context(ctx.context).view(plan, phase).model_dump_json(indent=2)
        uploads = UploadPrompts().listing(await ctx.context.repos.assets.uploads())
        return prompts.interview(catalog=catalog_prompt, state=state, uploads=uploads)

    return Agent[ProjectContext](
        name="interview",
        instructions=instructions,
        tools=[*INTERVIEW_TOOLS, set_slide_image, *visual_tools()],
        tool_use_behavior=StopAtTools(stop_at_tool_names=[ask_user_question.name]),
    )
