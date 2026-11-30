import asyncio
from collections.abc import AsyncIterator

import anyio
import structlog
from agents import Agent, RunConfig, Runner

from decks.agents.context import ProjectContext
from decks.agents.exceptions import AgentsError, TurnInProgressError
from decks.agents.models import ErrorEvent, RunStarted, StreamEvent, Token
from decks.agents.repos import ProjectRepositories
from decks.agents.services.events import SdkEventMapper
from decks.models.build import Phase

INTERVIEW_PHASES: frozenset[Phase] = frozenset({"draft", "interviewing", "review"})

DEFAULT_MAX_TURNS = 20  # model calls allowed in one chat turn
SHUTDOWN_SECONDS = 10  # time a cancelled turn gets to release its lock and close
logger = structlog.get_logger()


class ProjectRunner:
    """Run one chat turn of a project. It owns the agents; callers never build them."""

    def __init__(
        self,
        repositories: ProjectRepositories,
        interviewer: Agent[ProjectContext],
        deck_agent: Agent[ProjectContext],
        *,
        run_config: RunConfig | None = None,
        max_turns: int = DEFAULT_MAX_TURNS,
    ) -> None:
        self._repositories = repositories
        self._interviewer = interviewer
        self._deck_agent = deck_agent
        self._run_config = run_config or RunConfig()
        self._max_turns = max_turns
        self._tasks: set[asyncio.Task[None]] = set()

    def agent_for(self, phase: Phase) -> Agent[ProjectContext]:
        """Return the agent that owns ``phase``: the interviewer until the plan is approved."""
        return self._interviewer if phase in INTERVIEW_PHASES else self._deck_agent

    async def start(self, query: str, context: ProjectContext) -> AsyncIterator[StreamEvent]:
        """Take the turn lock and start the turn. Return its events, ending with ``done``.

        Raise ``TurnInProgressError`` at once when another turn holds the lock, so that the caller
        can answer with an error status. After that, errors arrive as an ``error`` event.
        """
        lock = context.repos.turn_lock
        if lock.locked():
            raise TurnInProgressError(context.repos.project_id)
        await lock.acquire()  # the lock is free, so this does not yield: no other turn gets in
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
            # The server can cancel this generator again at each await. Without the shield, that
            # cancel goes through the wait into the producer and stops its cleanup. The time
            # limit stops a hang.
            with anyio.move_on_after(SHUTDOWN_SECONDS, shield=True):
                await asyncio.gather(task, return_exceptions=True)

    async def _produce(self, query: str, context: ProjectContext) -> None:
        """Run the turn. Release the turn lock that ``start`` took, and always close the sink."""
        try:
            await self._run_turn(query, context)
        except AgentsError as exc:
            await context.sink.emit(ErrorEvent(code=type(exc).__name__, message=str(exc)))
        except Exception:  # the stream must always end with `done`
            logger.exception("turn_failed", project_id=context.repos.project_id)
            await context.sink.emit(
                ErrorEvent(code="InternalServerError", message="internal server error")
            )
        finally:
            context.repos.turn_lock.release()
            await context.sink.close()

    async def _run_turn(self, query: str, context: ProjectContext) -> None:
        phase = context.repos.project.load_state().phase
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
