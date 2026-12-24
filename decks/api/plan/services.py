from decks.agents.deck.services.writer_tasks import WriterTasks
from decks.agents.interview.services.interview import InterviewService
from decks.agents.runner import INTERVIEW_PHASES
from decks.api.chat.models import ChatTranscript
from decks.api.plan.exceptions import PlanLockedError
from decks.api.plan.models import PlanSnapshot
from decks.repos import ProjectRepositories, Repos


class PlanService:
    def __init__(self, repositories: ProjectRepositories, tasks: WriterTasks) -> None:
        self._repositories = repositories
        self._tasks = tasks

    async def get(self, project_id: str) -> PlanSnapshot:
        repos = await self._repositories.for_project(project_id)
        return await self._snapshot(repos)

    async def approve(self, project_id: str) -> PlanSnapshot:
        repos = await self._repositories.for_project(project_id)
        phase = await self._tasks.phase(repos)
        if phase not in INTERVIEW_PHASES:
            raise PlanLockedError(project_id, phase)
        await InterviewService(repos.plan).approve()
        return await self._snapshot(repos)

    async def _snapshot(self, repos: Repos) -> PlanSnapshot:
        plan = await repos.plan.get()
        phase = await self._tasks.phase(repos)
        transcript = await ChatTranscript.load(repos)
        return PlanSnapshot(
            plan=plan,
            phase=phase,
            pending_question=transcript.pending_question if phase in INTERVIEW_PHASES else None,
        )
