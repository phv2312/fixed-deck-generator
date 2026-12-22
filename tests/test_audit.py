from decks import audit, limits
from decks.jobs.models import HoldCode


def test_the_audit_lists_the_caps_and_the_holds() -> None:  # FR-30
    report = audit.report()

    assert f"WRITER_ATTEMPTS = 3: {limits.WRITER_ATTEMPTS.reason}" in report
    assert all(f"{code.value}: " in report for code in HoldCode)
