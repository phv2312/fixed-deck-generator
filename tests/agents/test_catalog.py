import pytest

from decks.agents.catalog import FALLBACK_KIND, SlideCatalog

CATALOG = SlideCatalog()
FRAMING = [kind for kind in CATALOG.kinds if CATALOG.family_of(kind) == "frame"]
FRAMED = [kind for kind in CATALOG.kinds if kind not in FRAMING]
NUMERIC = ["chart", "table", "breakdown", "funnel", "claim"]


def test_the_fallback_kind_is_registered() -> None:
    assert FALLBACK_KIND in CATALOG


@pytest.mark.parametrize("kind", FRAMED)
def test_every_body_slide_requires_a_takeaway(kind: str) -> None:
    assert "takeaway" in CATALOG.required_fields(kind)


@pytest.mark.parametrize("kind", FRAMING)
def test_a_framing_slide_has_no_takeaway(kind: str) -> None:
    assert "takeaway" not in CATALOG.required_fields(kind)


@pytest.mark.parametrize("kind", NUMERIC)
def test_a_slide_with_numbers_requires_a_source(kind: str) -> None:
    assert "source" in CATALOG.required_fields(kind)


def test_only_the_figure_kind_shows_a_picture() -> None:
    assert CATALOG.picture_kinds == ["figure"]
