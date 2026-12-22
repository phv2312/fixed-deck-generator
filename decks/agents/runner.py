import asyncio
from collections.abc import AsyncIterator

import anyio
import structlog
from agents import Agent, RunConfig, Runner
from agents.items import TResponseInputItem

from decks import limits
from decks.agents.context import ProjectContext
from decks.agents.deck.services.state import DeckState
from decks.agents.events import SdkEventMapper
from decks.agents.exceptions import AgentsError
from decks.agents.models import ErrorEvent, RunStarted, StreamEvent, Token, UsageUpdated
from decks.models.build import Phase
from decks.repos.exceptions import RepositoryError

INTERVIEW_PHASES: frozenset[Phase] = frozenset({"draft", "interviewing", "review"})

logger = structlog.get_logger()


class ProjectRunner:
    def __init__(
        self,
        interviewer: Agent[ProjectContext],
        deck_agent: Agent[ProjectContext],
        *,
        run_config: RunConfig | None = None,
        max_turns: int = limits.TURN_MODEL_CALLS.value,
    ) -> None:
        self._interviewer = interviewer
        self._deck_agent = deck_agent
        self._run_config = run_config or RunConfig()
        self._max_turns = max_turns

        # Keep a reference to each task, so that the GC does not collect it while it runs.
        # Ref: https://docs.python.org/3/library/asyncio-task.html#asyncio.create_task
        self._tasks: set[asyncio.Task[None]] = set()

    @property
    def _history_limit(self) -> int | None:
        settings = self._run_config.session_settings
        return settings.limit if settings else None

    def agent_for(self, phase: Phase) -> Agent[ProjectContext]:
        return self._interviewer if phase in INTERVIEW_PHASES else self._deck_agent

    async def start(self, query: str | None, context: ProjectContext) -> AsyncIterator[StreamEvent]:
        """Run one turn. A turn without ``query`` answers the reports of the writers."""
        context.request = query or ""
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
            with anyio.move_on_after(limits.TURN_SHUTDOWN_SECONDS.value, shield=True):
                await asyncio.wait([task])

    async def _produce(self, query: str | None, context: ProjectContext) -> None:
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
            try:
                await self._settle_usage(context)
            finally:
                await context.sink.close()

    async def _settle_usage(self, context: ProjectContext) -> None:
        """Store the tokens of the turn, also when it failed, and tell the client."""
        stored = await context.repos.usage.record(context.meter.total)
        if stored is not None and context.meter.total.requests:
            await context.sink.emit(UsageUpdated.of(stored))

    async def _run_turn(self, query: str | None, context: ProjectContext) -> None:
        repos = context.repos
        phase = (await repos.plan.get()).phase(await repos.project.phase())
        agent = self.agent_for(phase)
        await context.sink.emit(RunStarted(agent=agent.name, phase=phase))
        reports: dict[int, str] = {}
        turn: list[TResponseInputItem] = []
        if agent is self._deck_agent and context.jobs is not None:
            reports = await context.jobs.reports(repos.project_id)
            state = DeckState(await repos.chat.get_items(self._history_limit))
            note = state.note(await context.jobs.state(repos.project_id), reports.values())
            if note is not None:
                turn.append({"role": "developer", "content": note})
        if query is not None:
            turn.append({"role": "user", "content": query})
        elif context.jobs is not None:  # an answer in the question panel is their word too
            context.request = await context.jobs.answers(repos.project_id)
        result = Runner.run_streamed(
            agent,
            turn,
            context=context,
            session=context.repos.chat,
            run_config=self._run_config,
            max_turns=self._max_turns,
        )
        context.run_usage = result.context_wrapper.usage
        mapper = SdkEventMapper()
        try:
            async for raw in result.stream_events():
                event = mapper.map(raw)
                if event is not None:
                    await context.sink.emit(event)
                call = mapper.finished_call(raw)
                if call and agent is self._deck_agent and context.jobs is not None:
                    await context.jobs.tool_called(
                        repos.project_id,
                        call.name,
                        call.arguments,
                        failed=call.call_id in context.failed_calls,
                    )
        finally:
            # The SDK run goes on in its own task: stop it, so that no call is left uncounted.
            if not result.is_complete:
                result.cancel()
            context.meter.add(result.context_wrapper.usage)
            context.run_usage = None
        if context.jobs is not None and reports:
            await context.jobs.ack(list(reports))  # handled: the turn did not fail
        # A question ends the interviewer's run, so it has no reply text to stream.
        if not context.sink.has_emitted("token") and not context.sink.has_emitted("question"):
            await context.sink.emit(Token(text=str(result.final_output or "")))
