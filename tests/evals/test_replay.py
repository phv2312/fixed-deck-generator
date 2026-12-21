from pathlib import Path

import pytest
from agents import Agent, RunConfig, Runner
from agents.testing import ScriptedModel, assistant_message

from decks.agents.tape import RecordingModel, TapeEntry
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


@pytest.mark.parametrize("streamed", [True, False])
async def test_the_recorder_writes_what_a_replay_reads(tmp_path: Path, streamed: bool) -> None:
    path = tmp_path / "tape.jsonl"
    model = RecordingModel(ScriptedModel([[assistant_message("hi")]]), "deck", path)
    agent = Agent[None](name="deck", instructions="x")
    config = RunConfig(model=model, tracing_disabled=True)

    if streamed:
        result = Runner.run_streamed(agent, "Make the deck", run_config=config)
        async for _ in result.stream_events():
            pass
    else:
        await Runner.run(agent, [{"role": "user", "content": "Make the deck"}], run_config=config)

    [entry] = TapeEntry.load(path)
    assert (entry.role, entry.user) == ("deck", "Make the deck")
    assert entry.output[0].type == "message"
