from pathlib import Path

import pytest
from agents import RunConfig
from agents.testing import ScriptedModel, assistant_message, function_call

from decks.agents.models import StreamEvent
from decks.agents.runner import ProjectRunner
from decks.repos import Repos
from decks.repos.exceptions import ProjectNotFoundError
from tests.agents.conftest import make_runner, stream_turn
from tests.conftest import make_repositories


def _runner(model: ScriptedModel) -> ProjectRunner:
    return make_runner(RunConfig(model=model, tracing_disabled=True))


async def _collect(runner: ProjectRunner, repos: Repos, query: str) -> list[StreamEvent]:
    return [event async for event in await stream_turn(runner, repos, query)]


async def test_run_streams_events_and_saves_chat(repos: Repos) -> None:
    """A turn yields run_started, tool events, the reply as a token, and done."""
    model = ScriptedModel(
        [
            [function_call("set_meta", {"keys": ["audience"], "values": ["board"]}, call_id="c2")],
            [assistant_message("Noted. How many slides?")],
        ]
    )
    runner = _runner(model)
    events = await _collect(runner, repos, "deck for the board")
    types = [e.type for e in events]
    assert types[0] == "run_started"
    assert "plan_updated" in types
    assert types[-1] == "done"
    tokens = [e.text for e in events if e.type == "token"]
    assert "How many slides?" in "".join(tokens)
    assert len(await repos.chat.get_items()) > 0


async def test_unknown_project_is_rejected_before_the_turn(tmp_path: Path) -> None:
    """The caller resolves the project first, so an unknown project raises before a turn."""
    with pytest.raises(ProjectNotFoundError):
        await make_repositories(tmp_path).for_project("nope")


def test_agent_is_chosen_by_phase() -> None:
    """The interviewer owns the phases before approval; the deck agent owns the rest."""
    runner = _runner(ScriptedModel([]))
    assert runner.agent_for("interviewing").name == "interview"
    assert runner.agent_for("review").name == "interview"
    assert runner.agent_for("approved").name == "deck"
    assert runner.agent_for("generated").name == "deck"
