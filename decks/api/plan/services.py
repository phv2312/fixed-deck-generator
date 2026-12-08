from decks.agents import ProjectContext
from decks.agents.catalog import SlideCatalog
from decks.agents.runner import INTERVIEW_PHASES
from decks.api.chat.models import ChatTranscript
from decks.api.plan.exceptions import PlanLockedError
from decks.api.plan.models import PlanSnapshot
from decks.models.build import Phase
from decks.models.plan import Plan
from decks.repos import ProjectRepositories, Repos


class PlanService:
    def __init__(self, repositories: ProjectRepositories, catalog: SlideCatalog) -> None:
        self._repositories = repositories
        self._catalog = catalog

    async def get(self, project_id: str) -> PlanSnapshot:
        repos = await self._repositories.for_project(project_id)
        return await self._snapshot(repos)

    async def approve(self, project_id: str) -> PlanSnapshot:
        repos = await self._repositories.for_project(project_id)
        phase = (await repos.project.load_state()).phase
        if phase not in INTERVIEW_PHASES:
            raise PlanLockedError(project_id, phase)
        await ProjectContext.create(repos, slide_catalog=self._catalog).interview.approve()
        return await self._snapshot(repos)

    async def _snapshot(self, repos: Repos) -> PlanSnapshot:
        plan, phase = await self._load(repos)
        interview = ProjectContext.create(repos, slide_catalog=self._catalog).interview
        transcript = ChatTranscript(await repos.chat.get_items())
        return PlanSnapshot(
            plan=plan,
            phase=phase,
            variety=interview.variety(plan, complete=True),
            pending_question=transcript.pending_question if phase in INTERVIEW_PHASES else None,
        )

    @staticmethod
    async def _load(repos: Repos) -> tuple[Plan, Phase]:
        return (await repos.plan.load()) or Plan(), (await repos.project.load_state()).phase
