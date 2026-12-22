"""Start, run, pause and stop the programs of the projects."""

import asyncio
from collections import defaultdict
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from functools import partial
from uuid import uuid4

import structlog
from agents import Agent, RunContextWrapper, RunHooks
from agents.items import TResponseInputItem
from agents.usage import Usage
from pydantic import JsonValue

from decks.agents.exceptions import CallFailedError
from decks.agents.research.services import ResearchService
from decks.agents.usage import usage_of
from decks.exceptions import AppError
from decks.jobs.attempt import TRANSIENT_ERRORS
from decks.jobs.models import Question
from decks.jobs.repos import ProgramRepository, QuestionRepository
from decks.models.usage import TokenUsage
from decks.programs.exceptions import (
    CallBoundError,
    ProgramRunningError,
    ProgramsUnavailableError,
)
from decks.programs.models import CallKind, Program, Schema
from decks.programs.runner import ProgramRunner
from decks.programs.session import ProgramSession
from decks.repos import ProjectRepositories, Repos
from decks.repos.exceptions import TokenBudgetExceededError

logger = structlog.get_logger()

GO_ON, STOP = "Chạy tiếp", "Dừng"
CALLS_QUESTION = "Chương trình đã dùng hết {bound} lượt gọi. Cho chạy thêm?"
BUDGET_QUESTION = (
    "Chương trình đã hết ngân sách token. Tăng ngân sách dự án nếu cần. Cho chạy tiếp?"
)
PROVIDER_QUESTION = "Dịch vụ AI không phản hồi khi chương trình đang chạy. Chạy tiếp?"


class CallMeter(RunHooks):
    """The tokens of one call, checked against the budgets before each model request."""

    def __init__(self, programs: "Programs", program: Program, repos: Repos) -> None:
        self._programs = programs
        self._program = program
        self._repos = repos
        self.usage = Usage()

    async def on_llm_start(
        self,
        context: RunContextWrapper,
        agent: Agent,
        system_prompt: str | None,
        input_items: list[TResponseInputItem],
    ) -> None:
        self.usage = context.usage
        if self.total.total >= self._programs.task_tokens:
            raise CallFailedError(reason="the call used up its tokens")
        await self._programs.ensure_budget(self._program, self._repos)

    @property
    def total(self) -> TokenUsage:
        return usage_of(self.usage)


class Programs:
    """One program for each project at a time. It runs in the background, apart from the chat.

    It writes no file of the deck: its result is for the user.
    """

    def __init__(
        self,
        store: ProgramRepository,
        repositories: ProjectRepositories,
        questions: QuestionRepository,
        research: ResearchService,
        *,
        runner: ProgramRunner | None,
        token_bound: int,
        task_tokens: int,
    ) -> None:
        self._store = store
        self._repositories = repositories
        self._questions = questions
        self._research = research
        self._runner = runner
        self._token_bound = token_bound
        self.task_tokens = task_tokens  # for one call
        self._tasks: dict[str, asyncio.Task[None]] = {}  # by project
        self._meters: defaultdict[str, set[CallMeter]] = defaultdict(set)  # by program
        self._locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)  # by project

    async def latest(self, project_id: str) -> Program | None:
        await self._repositories.for_project(project_id)
        return await self._store.latest(project_id)

    async def start(self, project_id: str, goal: str) -> Program:
        """Write a program for ``goal`` and run it in the background."""
        if self._runner is None:
            raise ProgramsUnavailableError
        async with self._locks[project_id]:
            repos = await self._repositories.for_project(project_id)
            latest = await self._store.latest(project_id)
            if latest is not None and latest.active:
                raise ProgramRunningError(project_id)
            await repos.usage.ensure_available()
            plan = await repos.plan.get()
            slides = [
                {
                    "id": s.id,
                    "title": s.title,
                    "purpose": s.purpose,
                    "summary": s.content.summary,
                }
                for s in plan.slides
            ]
            program = Program(
                id=uuid4().hex,
                project_id=project_id,
                goal=goal,
                args={"goal": goal, "slides": slides},
                token_bound=self._token_bound,
            )
            await self._store.save(program)
            self._launch(program, repos)
            return program

    async def cancel(self, project_id: str) -> Program | None:
        async with self._locks[project_id]:
            await self._repositories.for_project(project_id)
            return await self._cancel(project_id)

    @asynccontextmanager
    async def stopped(self, project_id: str) -> AsyncGenerator[None]:
        """Cancel the program of the project, and start none inside the block."""
        async with self._locks[project_id]:
            await self._cancel(project_id)
            yield

    async def _cancel(self, project_id: str) -> Program | None:
        await self._stop(project_id)
        program = await self._store.latest(project_id)
        if program is not None and program.active:
            await self._questions.close_program(project_id, program.id)
            program.status, program.question_id = "cancelled", None
            await self._store.save(program)
        return program

    async def answered(self, project_id: str) -> None:
        """Go on with, or stop, a waiting program whose question was answered."""
        async with self._locks[project_id]:
            repos = await self._repositories.for_project(project_id)
            program = await self._store.latest(project_id)
            if program is None or program.status != "waiting" or program.question_id is None:
                return
            question = await self._questions.find(project_id, program.question_id)
            if question is None or question.answer is None:
                return
            if question.answer == GO_ON:
                program.go_on()
                await self._store.save(program)
                self._launch(program, repos)
            else:
                program.status, program.question_id = "cancelled", None
                await self._store.save(program)

    async def resume(self) -> None:
        """Go on with the programs that a restart stopped. The journal keeps what they did."""
        for program in await self._store.active():
            try:
                if program.status == "waiting":
                    await self.answered(program.project_id)
                elif self._runner is None:
                    program.status, program.error = "failed", str(ProgramsUnavailableError())
                    await self._store.save(program)
                else:
                    repos = await self._repositories.for_project(program.project_id)
                    self._launch(program, repos)
            except Exception:  # one project must not stop the others
                logger.exception("program_not_resumed", program_id=program.id)

    async def shutdown(self) -> None:
        for project_id in list(self._tasks):
            await self._stop(project_id)

    async def ensure_budget(self, program: Program, repos: Repos) -> None:
        """Raise when the project or the program used up its tokens, with the calls in flight."""
        pending = TokenUsage()
        for meter in self._meters[program.id]:
            pending = pending.plus(meter.total)
        await repos.usage.ensure_available(pending)
        used = program.tokens + pending.total
        if used >= program.token_bound:
            raise TokenBudgetExceededError(program.project_id, used, program.token_bound)

    def _launch(self, program: Program, repos: Repos) -> None:
        task = asyncio.create_task(self._execute(program, repos))
        self._tasks[program.project_id] = task

    async def _stop(self, project_id: str) -> None:
        task = self._tasks.pop(project_id, None)
        if task is not None:
            task.cancel()
            await asyncio.wait([task])

    async def _execute(self, program: Program, repos: Repos) -> None:
        assert self._runner is not None
        try:
            if not program.script:
                program.script = await self._metered(
                    program,
                    repos,
                    partial(self._research.write, program.goal, program.args),
                )
                program.status = "running"
                await self._store.save(program)
            session = ProgramSession(
                program,
                self._runner,
                answer=partial(self._answer, program, repos),
                save=self._store.save,
            )
            program.result = await session.run()
            program.status = "done"
        except CallBoundError as error:
            await self._pause(program, CALLS_QUESTION.format(bound=error.bound))
        except TokenBudgetExceededError:
            await self._pause(program, BUDGET_QUESTION)
        except TRANSIENT_ERRORS:
            await self._pause(program, PROVIDER_QUESTION)
        except AppError as error:
            logger.warning("program_failed", program_id=program.id, error=str(error))
            program.status, program.error = "failed", str(error)
        except Exception as error:
            logger.exception("program_failed", program_id=program.id)
            program.status, program.error = "failed", type(error).__name__
        await self._store.save(program)

    async def _answer(
        self,
        program: Program,
        repos: Repos,
        kind: CallKind,
        prompt: str,
        schema: Schema | None,
    ) -> JsonValue:
        return await self._metered(
            program, repos, partial(self._research.answer, kind, prompt, schema)
        )

    async def _metered[T](
        self, program: Program, repos: Repos, work: Callable[..., Awaitable[T]]
    ) -> T:
        """Do the work, and store its tokens, also when it failed or was cancelled."""
        meter = CallMeter(self, program, repos)
        self._meters[program.id].add(meter)
        try:
            return await work(hooks=meter)
        finally:
            self._meters[program.id].discard(meter)
            program.tokens += meter.total.total
            # Shielded: a cancel must not lose the count.
            await asyncio.shield(repos.usage.record(meter.total))

    async def _pause(self, program: Program, text: str) -> None:
        question = Question(text=text, options=[GO_ON, STOP], program_id=program.id)
        await self._questions.save(program.project_id, question)
        program.status, program.question_id = "waiting", question.id
