import asyncio
from collections.abc import AsyncIterator

import anyio
import structlog
from agents import Agent, RunConfig, Runner

from decks.agents.context import ProjectContext
from decks.agents.events import SdkEventMapper
from decks.agents.exceptions import AgentsError
from decks.agents.models import ErrorEvent, RunStarted, StreamEvent, Token
from decks.models.build import Phase
from decks.repos.exceptions import RepositoryError

INTERVIEW_PHASES: frozenset[Phase] = frozenset({"draft", "interviewing", "review"})

DEFAULT_MAX_TURNS = 20  # model calls allowed in one chat turn
SHUTDOWN_SECONDS = 10  # time that a cancelled turn gets for its cleanup
logger = structlog.get_logger()


class ProjectRunner:
    """Run one chat turn of a project. It owns the agents; callers never build them."""

    def __init__(
        self,
        interviewer: Agent[ProjectContext],
        deck_agent: Agent[ProjectContext],
        *,
        run_config: RunConfig | None = None,
        max_turns: int = DEFAULT_MAX_TURNS,
    ) -> None:
        self._interviewer = interviewer
        self._deck_agent = deck_agent
        self._run_config = run_config or RunConfig()
        self._max_turns = max_turns

        # Keep the reference of Task
        # Ref: https://docs.python.org/3/library/asyncio-task.html#asyncio.create_task
        self._tasks: set[asyncio.Task[None]] = set()

    def agent_for(self, phase: Phase) -> Agent[ProjectContext]:
        return self._interviewer if phase in INTERVIEW_PHASES else self._deck_agent

    async def start(self, query: str, context: ProjectContext) -> AsyncIterator[StreamEvent]:
        # Prevent background tasks being collected by the GC
        task = asyncio.create_task(self._produce(query, context))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

        return self._stream(task, context)

    async def _stream(
        self, task: asyncio.Task[None], context: ProjectContext
    ) -> AsyncIterator[StreamEvent]:
        try:
            async for event in context.sink.events():
                yield event
        finally:
            task.cancel()
            # Shielded: the server may cancel this reader too, and the project lock must
            # stay held until the turn finished its cleanup.
            with anyio.move_on_after(SHUTDOWN_SECONDS, shield=True):
                await asyncio.wait([task])

    async def _produce(self, query: str, context: ProjectContext) -> None:
        try:
            await self._run_turn(query, context)
        except (AgentsError, RepositoryError) as exc:
            await context.sink.emit(ErrorEvent(code=type(exc).__name__, message=str(exc)))
        except Exception:
            logger.exception("turn_failed", project_id=context.repos.project_id)
            await context.sink.emit(
                ErrorEvent(code="InternalServerError", message="internal server error")
            )
        finally:
            await context.sink.close()

    async def _run_turn(self, query: str, context: ProjectContext) -> None:
        phase = (await context.repos.project.load_state()).phase
        agent = self.agent_for(phase)
        await context.sink.emit(RunStarted(agent=agent.name, phase=phase))
        result = Runner.run_streamed(
            agent,
            query,
            context=context,
            session=context.repos.chat,
            run_config=self._run_config,
            max_turns=self._max_turns,
        )
        mapper = SdkEventMapper()
        async for raw in result.stream_events():
            event = mapper.map(raw)
            if event is not None:
                await context.sink.emit(event)
        # A question ends the interviewer's run, so it has no reply text to stream.
        if not context.sink.has_emitted("token") and not context.sink.has_emitted("question"):
            await context.sink.emit(Token(text=str(result.final_output or "")))
