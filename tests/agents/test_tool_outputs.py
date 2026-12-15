from decks.agents.deck.models import CheckReport
from decks.agents.tool_errors import GENERIC_TOOL_ERROR
from decks.agents.tool_outputs import parse_output


def test_parse_output_reads_tool_json() -> None:
    parsed = parse_output(CheckReport.of([]).model_dump_json(), CheckReport)
    assert parsed is not None
    assert parsed.ok


def test_parse_output_rejects_error_text() -> None:
    assert parse_output(GENERIC_TOOL_ERROR, CheckReport) is None
