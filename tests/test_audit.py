from pathlib import Path

from decks import limits
from decks.models.holds import HoldCode
from scripts.audit import Audit
from tests.conftest import make_repositories


async def test_the_audit_lists_the_caps_the_holds_and_counts_the_overrides(  # FR-30
    tmp_path: Path,
) -> None:
    repositories = make_repositories(tmp_path)
    for name, count in (("a", 2), ("b", 0), ("c", 1)):
        repos = await repositories.create(name, name)
        for number in range(count):
            await repos.review.override(f"hold{number}")
    audit = Audit(repositories)

    report = await audit.report()

    assert await audit.overrides() == {"a": 2, "c": 1}
    assert "total: 3" in report
    assert f"WRITER_ATTEMPTS = 3: {limits.WRITER_ATTEMPTS.reason}" in report
    assert all(f"{code.value} (" in report for code in HoldCode)
