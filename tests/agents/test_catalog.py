import pytest

from decks.agents.catalog import KIND_ALIASES, SlideCatalog


def test_aliases_point_to_registered_kinds() -> None:
    catalog = SlideCatalog()
    assert all(target in catalog for target in KIND_ALIASES.values())
    assert not any(old in catalog for old in KIND_ALIASES)


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("agenda_list", "agenda"),
        ("roadmap", "gantt"),
        ("title", "title"),
        ("unknown", "unknown"),
        (None, None),
    ],
)
def test_resolve_follows_aliases(kind: str | None, expected: str | None) -> None:
    assert SlideCatalog().resolve(kind) == expected
