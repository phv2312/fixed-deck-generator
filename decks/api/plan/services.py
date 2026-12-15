from decks.agents.events import EventSink
from decks.agents.interview.services.advisor import PlanAdvisor
from decks.agents.interview.services.interview import InterviewService
from decks.agents.runner import INTERVIEW_PHASES
from decks.api.chat.models import ChatTranscript
from decks.api.plan.exceptions import PlanLockedError
from decks.api.plan.models import PlanSnapshot
from decks.repos import ProjectRepositories, Repos


class PlanService:
    def __init__(self, repositories: ProjectRepositories) -> None:
        self._repositories = repositories

    async def get(self, project_id: str) -> PlanSnapshot:
        repos = await self._repositories.for_project(project_id)
        return await self._snapshot(repos)

    async def approve(self, project_id: str) -> PlanSnapshot:
        repos = await self._repositories.for_project(project_id)
        plan = await repos.plan.get()
        phase = plan.phase(await repos.project.phase())
        if phase not in INTERVIEW_PHASES:
            raise PlanLockedError(project_id, phase)
        await InterviewService(repos.plan, EventSink()).approve()
        return await self._snapshot(repos)

    async def _snapshot(self, repos: Repos) -> PlanSnapshot:
        plan = await repos.plan.get()
        phase = plan.phase(await repos.project.phase())
        transcript = ChatTranscript(await repos.chat.get_items())
        return PlanSnapshot(
            plan=plan,
            phase=phase,
            issues=[f"slide {i.slide_id}: {i.fix}" for i in PlanAdvisor().issues(plan)],
            pending_question=transcript.pending_question if phase in INTERVIEW_PHASES else None,
        )
