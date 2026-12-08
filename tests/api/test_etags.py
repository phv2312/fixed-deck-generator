import pytest

from decks.api.etags import ETags


def test_header_quotes_the_revision() -> None:
    assert ETags.header_of("abc123") == '"abc123"'


@pytest.mark.parametrize(
    ("header", "revision"),
    [
        ('"abc123"', "abc123"),
        ('W/"abc123"', "abc123"),
        ('"abc123", "other"', "abc123"),
        ("", None),
        (None, None),
        ('""', None),
    ],
)
def test_revision_is_read_from_if_none_match(header: str | None, revision: str | None) -> None:
    assert ETags.revision_of(header) == revision
