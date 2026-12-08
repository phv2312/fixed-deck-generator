from decks.agents.tool_errors import GENERIC_TOOL_ERROR
from decks.agents.tool_outputs import parse_output
from decks.visuals.models import VisualResult


def test_parse_output_reads_tool_json() -> None:
    text = VisualResult(ok=True, id="v1", path="assets/v1.png", alt="a").model_dump_json()
    parsed = parse_output(text, VisualResult)
    assert parsed is not None
    assert parsed.ok


def test_parse_output_rejects_error_text() -> None:
    assert parse_output(GENERIC_TOOL_ERROR, VisualResult) is None
