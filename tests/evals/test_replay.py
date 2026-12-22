from pathlib import Path

import pytest

from decks.agents.interview.factories import build_interview_agent
from decks.agents.tape import RecordingEngine, TapeEntry
from decks.repos import Repos
from tests.agents.conftest import make_context
from tests.agents.scripted import (
    ScriptedModel,
    assistant_message,
    function_call,
    scripted_engine,
)
from tests.evals.replay import Replay

SESSIONS = Path(__file__).parent / "sessions"
RECORDED = sorted(p for p in SESSIONS.iterdir() if p.is_dir())


@pytest.mark.parametrize("session", RECORDED, ids=lambda p: p.name)
async def test_a_recorded_session_is_not_worse_than_its_baseline(  # FR-29
    session: Path, tmp_path: Path
) -> None:
    replay = Replay(session, tmp_path)

    metrics = await replay.run()

    assert metrics.worse_than(replay.baseline) == [], metrics


async def test_more_wasted_work_is_a_regression(tmp_path: Path) -> None:  # FR-29
    """The deck agent of this copy of a session calls the writers for p2 twice."""
    source = SESSIONS / "retry_a_slide"
    lines = (source / "tape.jsonl").read_text(encoding="utf-8").splitlines()
    again = next(line for line in lines if "Say the revenue" in line)
    at = lines.index(again) + 1
    repeated = again.replace('"call-2"', '"call-2b"').replace('"It was 12 million."', "null")
    rewrite = next(line for line in reversed(lines) if '"role":"writer"' in line)
    worse = tmp_path / "session"
    worse.mkdir()
    for name in ("plan.json", "baseline.json"):
        (worse / name).write_text((source / name).read_text(encoding="utf-8"), encoding="utf-8")
    tape = [*lines[:at], repeated, *lines[at:], rewrite]
    (worse / "tape.jsonl").write_text("\n".join(tape), encoding="utf-8")

    replay = Replay(worse, tmp_path / "workspace")
    metrics = await replay.run()

    assert metrics.worse_than(replay.baseline) == ["wasted_actions: 0 -> 1"]


async def test_the_recorder_writes_what_a_replay_reads(tmp_path: Path, repos: Repos) -> None:
    path = tmp_path / "tape.jsonl"
    model = ScriptedModel(
        [
            [function_call("set_meta", {"keys": [], "values": []}, call_id="c1")],
            [assistant_message("hi")],
        ]
    )
    engine = RecordingEngine(scripted_engine(model), "deck", path)
    stream = engine.stream(
        build_interview_agent(),
        [{"role": "user", "content": "Make the deck"}],
        context=make_context(repos),
        session=repos.chat,
        max_turns=2,
    )

    async for _ in stream.steps():
        pass

    first, second = TapeEntry.load(path)
    assert (first.role, first.user, first.output[0].type) == (
        "deck",
        "Make the deck",
        "function_call",
    )
    assert (second.user, second.text) == (None, "hi")
