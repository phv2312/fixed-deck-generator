import logging
from collections.abc import Iterator

import pytest
import structlog

from decks.api.log_setup import LogSetup


@pytest.fixture
def restored_logging() -> Iterator[None]:
    root = logging.getLogger()
    handlers, level, config = root.handlers, root.level, structlog.get_config()
    yield
    root.handlers, root.level = handlers, level
    structlog.configure(**config)


@pytest.mark.parametrize("json_logs", [False, True])
@pytest.mark.usefixtures("restored_logging")
def test_a_logged_traceback_has_no_local_variables(
    capsys: pytest.CaptureFixture[str], *, json_logs: bool
) -> None:
    LogSetup(json_logs=json_logs).configure()

    try:
        api_key = "sk-" + "very-secret"
        raise ValueError(len(api_key))
    except ValueError:
        structlog.get_logger("probe").exception("failed")

    printed = capsys.readouterr().err
    assert "ValueError" in printed
    assert "very-secret" not in printed.replace('"sk-" + "very-secret"', "")
