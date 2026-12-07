from agents import Agent, RunContextWrapper, StopAtTools

from decks.agents.context import ProjectContext
from decks.agents.prompts import AgentPrompts
from decks.agents.tools.interview import INTERVIEW_TOOLS, ask_user_question
from decks.agents.tools.visual import visual_tools


def build_interview_agent(catalog_prompt: str) -> Agent[ProjectContext]:
    """Create the interview agent. A question to the user ends its run.

    The model comes from the ``RunConfig`` of the run.
    """

    prompts = AgentPrompts()

    async def instructions(ctx: RunContextWrapper[ProjectContext], _: Agent[ProjectContext]) -> str:
        state = (await ctx.context.interview.snapshot()).model_dump_json(indent=2)
        return prompts.interview(catalog=catalog_prompt, state=state)

    return Agent[ProjectContext](
        name="interview",
        instructions=instructions,
        tools=[*INTERVIEW_TOOLS, *visual_tools()],
        tool_use_behavior=StopAtTools(stop_at_tool_names=[ask_user_question.name]),
    )
