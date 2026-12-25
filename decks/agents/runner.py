import asyncio
import math
from collections.abc import AsyncIterator, Callable
from contextlib import nullcontext

import anyio
import structlog
from anyio.streams.memory import MemoryObjectReceiveStream, MemoryObjectSendStream
from pydantic_ai import Agent, UsageLimits, capture_run_conversation
from pydantic_ai.conversation import Conversation
from pydantic_ai.run import AgentRunResultEvent
from pydantic_ai.usage import RunUsage
from pydantic_ai_harness.sub_agents import DelegationReports, DelegationTasks

from decks import limits
from decks.agents.context import ProjectContext
from decks.agents.deck.services.writer_tasks import WriterTasks
from decks.agents.events import ClientEvents
from decks.agents.exceptions import AgentsError, ModelRunError
from decks.agents.models import (
    Done,
    ErrorEvent,
    Question,
    QuestionEvent,
    RunStarted,
    StreamEvent,
    UsageUpdated,
)
from decks.agents.usage import RunTokens
from decks.models.build import Phase
from decks.repos.exceptions import RepositoryError

INTERVIEW_PHASES: frozenset[Phase] = frozenset({"draft", "interviewing", "review"})

logger = structlog.get_logger()

# Gives one event to the client. It never waits, so a slow client does not slow the turn.
type Emit = Callable[[StreamEvent], None]


class ProjectRunner:
    def __init__(
        self,
        interviewer: Agent[ProjectContext, str | Question],
        deck_agent: Agent[ProjectContext, str],
        *,
        tasks: DelegationTasks,
        history_limit: int = limits.HISTORY_ITEMS.value,
        max_turns: int = limits.TURN_MODEL_CALLS.value,
    ) -> None:
        self._interviewer = interviewer
        self._deck_agent = deck_agent
        self._tasks_of_writers = tasks  # they live on after a turn ends
        self._history_limit = history_limit
        self._max_turns = max_turns

        # Keep a reference to each task, so that the GC does not collect it while it runs.
        # Ref: https://docs.python.org/3/library/asyncio-task.html#asyncio.create_task
        self._tasks: set[asyncio.Task[None]] = set()

    def agent_for(self, phase: Phase) -> Agent[ProjectContext, str | Question]:
        return self._interviewer if phase in INTERVIEW_PHASES else self._deck_agent

    async def start(self, query: str, context: ProjectContext) -> AsyncIterator[StreamEvent]:
        """Run one turn."""
        # A task of its own: a client that goes away cancels the turn at one known place.
        send, receive = anyio.create_memory_object_stream[StreamEvent](math.inf)
        task = asyncio.create_task(self._produce(query, context, send))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

        return self._stream(task, receive)

    async def _stream(
        self, task: asyncio.Task[None], receive: MemoryObjectReceiveStream[StreamEvent]
    ) -> AsyncIterator[StreamEvent]:
        try:
            async for event in receive:
                yield event
        finally:
            task.cancel()
            # Shielded: the server may cancel this reader too, and the project lock must
            # stay held until the turn finished its cleanup.
            with anyio.move_on_after(limits.TURN_SHUTDOWN_SECONDS.value, shield=True):
                await asyncio.wait([task])
            receive.close()

    async def _produce(
        self, query: str, context: ProjectContext, send: MemoryObjectSendStream[StreamEvent]
    ) -> None:
        emit: Emit = send.send_nowait
        with send:
            try:
                await self._run_turn(query, context, emit)
            except Exception as exc:
                # A failed model run can quote the output of its process: it stays in the log.
                if isinstance(exc, AgentsError | RepositoryError) and not isinstance(
                    exc, ModelRunError
                ):
                    emit(ErrorEvent(code=type(exc).__name__, message=str(exc)))
                    return
                logger.exception("turn_failed", project_id=context.repos.project_id)
                emit(ErrorEvent(code="InternalServerError", message="internal server error"))
            finally:
                try:
                    await self._settle_usage(context, emit)
                finally:
                    emit(Done())

    async def _settle_usage(self, context: ProjectContext, emit: Emit) -> None:
        """Store the tokens of the turn, also when it failed, and tell the client."""
        stored = await context.repos.usage.record(context.meter.total)
        if stored is not None and context.meter.total.requests:
            emit(UsageUpdated.of(stored))

    async def _run_turn(self, query: str, context: ProjectContext, emit: Emit) -> None:
        phase = await WriterTasks(self._tasks_of_writers).phase(context.repos)
        agent = self.agent_for(phase)
        emit(RunStarted(agent=agent.name or "", phase=phase))
        output = await self._run_agent(agent, query, context, emit)
        if isinstance(output, Question):
            emit(QuestionEvent(**output.model_dump()))

    async def _run_agent(
        self,
        agent: Agent[ProjectContext, str | Question],
        query: str,
        context: ProjectContext,
        emit: Emit,
    ) -> str | Question:
        """Continue the conversation of the project, and store it also when the run fails."""
        project_id = context.repos.project_id
        store = context.repos.conversation
        conversation = await store.load(project_id, limit=self._history_limit) or Conversation(
            conversation_id=project_id
        )
        conversation.usage = RunUsage()  # so that the limits and the meter count this turn only
        # Puts what the writers report since the last turn into this one.
        reports = (
            [DelegationReports(self._tasks_of_writers, conversation_id=project_id, priority="asap")]
            if agent is self._deck_agent
            else []
        )
        # Only the deck agent has writers, which its owner keeps running after the turn.
        binding = self._tasks_of_writers.bind() if agent is self._deck_agent else nullcontext()
        output: str | Question = ""  # the last event of a run that does not fail has it
        with binding, capture_run_conversation() as captured:
            try:
                async with agent.run_stream_events(
                    query,
                    conversation=conversation,
                    deps=context,
                    capabilities=reports,
                    usage_limits=UsageLimits(request_limit=self._max_turns),
                    # A call that Pydantic AI rejects goes back until the turns run out.
                    retries=self._max_turns,
                ) as events:
                    async for event in events:
                        if isinstance(event, AgentRunResultEvent):
                            output = event.result.output
                        elif (told := ClientEvents.of(event)) is not None:
                            emit(told)
                return output
            finally:
                if (ran := captured.conversation) is not None:
                    context.meter.add(RunTokens.of(ran.usage))
                    await store.save(ran, scope=project_id)
