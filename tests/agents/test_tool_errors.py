from pydantic import ValidationError
from structlog.testing import capture_logs

from decks.agents.tool_errors import GENERIC_TOOL_ERROR, failure_text
from decks.models.exceptions import InvalidThemeError
from decks.models.plan import ImageRef
from decks.repos.exceptions import SlideNotFoundError
from decks.slides.exceptions import ChromeNotFoundError


def test_feature_error_gives_its_message() -> None:
    assert failure_text(SlideNotFoundError("p9")) == "slide p9 does not exist"


def test_model_error_gives_its_message() -> None:
    error = InvalidThemeError(theme="purple", allowed=["green"])
    assert failure_text(error) == str(error)


def test_validation_error_gives_each_message_without_the_input() -> None:
    try:
        ImageRef(id="x", path="assets/x.png")
    except ValidationError as error:
        text = failure_text(error)
    assert text.startswith("id:")
    assert "input_value" not in text


def test_slide_engine_error_gives_its_message() -> None:
    assert failure_text(ChromeNotFoundError()) == str(ChromeNotFoundError())


def test_other_error_is_logged_and_hidden() -> None:
    with capture_logs() as logs:
        text = failure_text(OSError("/srv/secret/path: permission denied"))
    assert text == GENERIC_TOOL_ERROR
    assert logs[0]["event"] == "tool_failed"
    assert logs[0]["error_type"] == "OSError"
