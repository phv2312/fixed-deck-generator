import asyncio
from pathlib import Path

import anyio
import pytest
from agents import RunConfig
from agents.testing import ScriptedModel, assistant_message
from structlog.testing import capture_logs

from decks.agents.context import ProjectContext
from decks.agents.exceptions import TurnInProgressError
from decks.agents.models import StreamEvent, Token
from decks.agents.repos import ProjectLocks, ProjectRepositories
from decks.agents.runner import ProjectRunner
from tests.agents.conftest import make_context, make_runner, stream_turn


@pytest.fixture
def repositories(tmp_path: Path) -> ProjectRepositories:
    """Repositories with projects 'a' and 'b'."""
    repositories = ProjectRepositories(tmp_path, ProjectLocks())
    repositories.create("a", "A")
    repositories.create("b", "B")
    return repositories


def _runner(repositories: ProjectRepositories, steps: list) -> ProjectRunner:
    config = RunConfig(model=ScriptedModel(steps), tracing_disabled=True)
    return make_runner(repositories, config)


async def _types(runner: ProjectRunner, project_id: str) -> list[StreamEvent]:
    return [event async for event in await stream_turn(runner, project_id, "hi")]


class SlowRunner(ProjectRunner):
    """A runner whose turn emits one token, waits until it is cancelled, then cleans up."""

    cleaned = False

    async def _run_turn(self, query: str, context: ProjectContext) -> None:
        await context.sink.emit(Token(text="working"))
        try:
            await asyncio.sleep(60)
        finally:
            await asyncio.sleep(0.05)  # cleanup that awaits, like closing a client
            self.cleaned = True


class LeakyError(Exception):
    """A defect whose message holds internal data."""

    def __str__(self) -> str:
        return "/srv/secret: boom"


class BrokenRunner(ProjectRunner):
    """A runner whose turn fails with a defect."""

    async def _run_turn(self, query: str, context: ProjectContext) -> None:
        raise LeakyError


async def test_busy_project_is_rejected_before_the_stream(
    repositories: ProjectRepositories,
) -> None:
    """A turn on a project whose turn lock is held raises before any event."""
    runner = _runner(repositories, [])
    async with repositories.for_project("a").turn_lock:
        with pytest.raises(TurnInProgressError):
            await stream_turn(runner, "a", "hi")


async def test_second_start_is_rejected_before_the_first_stream_is_read(
    repositories: ProjectRepositories,
) -> None:
    """``start`` takes the lock at once, so a second ``start`` cannot slip in."""
    runner = _runner(repositories, [[assistant_message("one")]])
    first = await stream_turn(runner, "a", "hi")
    with pytest.raises(TurnInProgressError):
        await stream_turn(runner, "a", "again")
    assert [e.type async for e in first][-1] == "done"


async def test_other_project_is_not_blocked(repositories: ProjectRepositories) -> None:
    """A held lock on project 'a' does not block project 'b'."""
    runner = _runner(repositories, [[assistant_message("ok")]])
    async with repositories.for_project("a").turn_lock:
        events = await _types(runner, "b")
    assert events[0].type == "run_started"
    assert events[-1].type == "done"


async def test_lock_released_after_stream(repositories: ProjectRepositories) -> None:
    """The lock is free after a normal turn, so the next turn runs."""
    runner = _runner(repositories, [[assistant_message("one")], [assistant_message("two")]])
    await _types(runner, "a")
    assert not repositories.for_project("a").turn_lock.locked()
    events = await _types(runner, "a")
    assert "error" not in [e.type for e in events]


async def test_lock_released_after_error(repositories: ProjectRepositories) -> None:
    """A failing turn still frees the lock."""
    runner = _runner(repositories, [])
    events = await _types(runner, "a")
    assert "error" in [e.type for e in events]
    assert not repositories.for_project("a").turn_lock.locked()


async def test_defect_gives_a_generic_error_event(repositories: ProjectRepositories) -> None:
    """A defect is logged and gives ``InternalServerError`` with no internal detail."""
    runner = make_runner(repositories, RunConfig(tracing_disabled=True), runner_class=BrokenRunner)
    with capture_logs() as logs:
        events = await _types(runner, "a")
    assert [e.type for e in events] == ["error", "done"]
    assert events[0].code == "InternalServerError"
    assert "secret" not in events[0].message
    assert logs[0]["event"] == "turn_failed"


async def test_lock_released_when_consumer_stops(repositories: ProjectRepositories) -> None:
    """Closing the stream early cancels the turn and frees the lock."""
    runner = _runner(repositories, [[assistant_message("one")]])
    stream = await stream_turn(runner, "a", "hi")
    await anext(stream)
    await stream.aclose()
    assert not repositories.for_project("a").turn_lock.locked()


async def test_lock_released_when_the_server_cancels_the_consumer(
    repositories: ProjectRepositories,
) -> None:
    """A cancel scope cancels the consumer again at each await.

    The cleanup of the turn still runs to its end, and the lock is free.
    """
    runner = make_runner(repositories, RunConfig(tracing_disabled=True), runner_class=SlowRunner)
    repos = repositories.for_project("a")
    stream = await runner.start("hi", make_context(repos))

    async def consume() -> None:
        async for _ in stream:
            pass

    async with anyio.create_task_group() as group:
        group.start_soon(consume)
        await anyio.sleep(0.05)
        group.cancel_scope.cancel()
    assert isinstance(runner, SlowRunner)
    assert runner.cleaned
    assert not repos.turn_lock.locked()
