import asyncio

from agents import RunConfig
from structlog.testing import capture_logs

from decks.agents.context import ProjectContext
from decks.agents.models import Token
from decks.agents.runner import ProjectRunner
from decks.repos import Repos
from tests.agents.conftest import make_runner, stream_turn


class LeakyError(Exception):
    def __str__(self) -> str:
        return "/srv/secret: boom"


class BrokenRunner(ProjectRunner):
    async def _run_turn(self, query: str, context: ProjectContext) -> None:
        raise LeakyError


async def test_defect_gives_a_generic_error_event(repos: Repos) -> None:
    runner = make_runner(RunConfig(tracing_disabled=True), runner_class=BrokenRunner)
    with capture_logs() as logs:
        events = [event async for event in await stream_turn(runner, repos, "hi")]
    assert [e.type for e in events] == ["error", "done"]
    assert events[0].code == "InternalServerError"
    assert "secret" not in events[0].message
    assert logs[0]["event"] == "turn_failed"


class SlowCleanupRunner(ProjectRunner):
    cleaned = False

    async def _run_turn(self, query: str, context: ProjectContext) -> None:
        await context.sink.emit(Token(text="a"))
        try:
            await asyncio.Event().wait()
        finally:
            await asyncio.sleep(0)  # a cleanup that needs the loop again
            self.cleaned = True


async def test_closing_the_stream_waits_for_the_turn_to_stop(repos: Repos) -> None:
    runner = make_runner(RunConfig(tracing_disabled=True), runner_class=SlowCleanupRunner)
    events = await stream_turn(runner, repos, "hi")
    await anext(events)
    await events.aclose()
    assert runner.cleaned
