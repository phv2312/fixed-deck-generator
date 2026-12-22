from collections.abc import Iterator

import pytest
from agents import custom_span, function_span, generation_span, set_trace_processors, trace
from structlog.testing import capture_logs

from decks.agents.trace_log import TraceLog


@pytest.fixture
def traced() -> Iterator[None]:
    set_trace_processors([TraceLog()])
    yield
    set_trace_processors([])


@pytest.mark.usefixtures("traced")
def test_each_model_and_tool_step_is_logged_without_its_content() -> None:
    with capture_logs() as logs, trace("turn", disabled=False):
        with generation_span(usage={"input_tokens": 7, "output_tokens": 3}):
            pass
        with function_span("status", input="secret words", output="more of them"):
            pass
        with custom_span("inner"):
            pass

    assert [(e["event"], e["kind"], e["name"]) for e in logs] == [
        ("agent_step", "generation", None),
        ("agent_step", "function", "status"),
    ]
    assert logs[0]["input_tokens"] == 7 and logs[0]["output_tokens"] == 3
    assert all(e["ms"] >= 0 and e["error"] is None for e in logs)
    assert "secret" not in str(logs)
