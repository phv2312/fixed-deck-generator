from decks import audit, limits


def test_the_audit_lists_the_caps() -> None:
    assert f"WRITER_ATTEMPTS = 3: {limits.WRITER_ATTEMPTS.reason}" in audit.report()
