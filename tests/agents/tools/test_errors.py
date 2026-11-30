from typing import Any

from agents import ModelBehaviorError, RunContextWrapper
from pydantic import ValidationError
from structlog.testing import capture_logs

from decks.agents.exceptions import SlideNotFoundError
from decks.agents.tools.errors import GENERIC_TOOL_ERROR, tool_error
from decks.models.chart import ChartSpec
from decks.models.exceptions import TableRowIndexError

CTX: RunContextWrapper[Any] = RunContextWrapper(None)


def test_feature_error_gives_its_message() -> None:
    """An agent-layer error tells the model what was wrong."""
    assert tool_error(CTX, SlideNotFoundError("p9")) == "slide p9 does not exist"


def test_model_error_gives_its_message() -> None:
    """A domain model error from the input of the model gives its message."""
    error = TableRowIndexError(index=9, last=2)
    assert tool_error(CTX, error) == str(error)


def test_validation_error_gives_each_message_without_the_input() -> None:
    """A model that the tool builds gives its messages, so the model can correct the call."""
    try:
        ChartSpec(type="column", categories=["a", "b"], series={"S": [1]})
    except ValidationError as error:
        text = tool_error(CTX, error)
    assert "series 'S' needs 2 values" in text
    assert "input_value" not in text


def test_invalid_arguments_give_the_sdk_message() -> None:
    """Arguments that are not valid give the SDK message."""
    error = ModelBehaviorError("Invalid JSON input for tool set_meta")
    assert tool_error(CTX, error) == "Invalid JSON input for tool set_meta"


def test_other_error_is_logged_and_hidden() -> None:
    """An unexpected error is logged, and the model gets no internal detail."""
    with capture_logs() as logs:
        text = tool_error(CTX, OSError("/srv/secret/path: permission denied"))
    assert text == GENERIC_TOOL_ERROR
    assert logs[0]["event"] == "tool_failed"
    assert logs[0]["error_type"] == "OSError"
