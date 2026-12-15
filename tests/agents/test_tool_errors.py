from typing import Any

from agents import ModelBehaviorError, RunContextWrapper
from pydantic import ValidationError
from structlog.testing import capture_logs

from decks.agents.tool_errors import GENERIC_TOOL_ERROR, tool_error
from decks.models.exceptions import InvalidThemeError
from decks.models.plan import ImageRef
from decks.repos.exceptions import SlideNotFoundError
from decks.slides.exceptions import ChromeNotFoundError

CTX: RunContextWrapper[Any] = RunContextWrapper(None)


def test_feature_error_gives_its_message() -> None:
    assert tool_error(CTX, SlideNotFoundError("p9")) == "slide p9 does not exist"


def test_model_error_gives_its_message() -> None:
    error = InvalidThemeError(theme="purple", allowed=["green"])
    assert tool_error(CTX, error) == str(error)


def test_validation_error_gives_each_message_without_the_input() -> None:
    try:
        ImageRef(id="x", path="assets/x.png")
    except ValidationError as error:
        text = tool_error(CTX, error)
    assert text.startswith("id:")
    assert "input_value" not in text


def test_slide_engine_error_gives_its_message() -> None:
    assert tool_error(CTX, ChromeNotFoundError()) == str(ChromeNotFoundError())


def test_invalid_arguments_give_the_sdk_message() -> None:
    error = ModelBehaviorError("Invalid JSON input for tool set_meta")
    assert tool_error(CTX, error) == "Invalid JSON input for tool set_meta"


def test_other_error_is_logged_and_hidden() -> None:
    with capture_logs() as logs:
        text = tool_error(CTX, OSError("/srv/secret/path: permission denied"))
    assert text == GENERIC_TOOL_ERROR
    assert logs[0]["event"] == "tool_failed"
    assert logs[0]["error_type"] == "OSError"
