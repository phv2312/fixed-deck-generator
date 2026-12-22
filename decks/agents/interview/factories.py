from decks.agents.context import ProjectContext
from decks.agents.engine import AgentSpec
from decks.agents.interview.prompts import InterviewPrompts
from decks.agents.interview.services.advisor import PlanAdvisor
from decks.agents.interview.tools import ASK_USER_QUESTION, INTERVIEW_TOOLS
from decks.agents.upload.prompts import UploadPrompts


def build_interview_agent() -> AgentSpec[ProjectContext]:
    prompts = InterviewPrompts()

    async def instructions(context: ProjectContext) -> str:
        repos = context.repos
        plan = await repos.plan.get()
        phase = plan.phase(await repos.project.phase())
        state = PlanAdvisor().view(plan, phase).model_dump_json(indent=2)
        uploads = UploadPrompts().listing(await repos.assets.uploads())
        return prompts.interview(state=state, uploads=uploads)

    return AgentSpec[ProjectContext](
        name="interview",
        instructions=instructions,
        tools=INTERVIEW_TOOLS,
        stop_at=frozenset({ASK_USER_QUESTION.name}),
    )
