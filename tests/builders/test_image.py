import pytest

from decks.builders.pictures.image import pic
from decks.models.elements import Image


@pytest.mark.parametrize(
    ("src", "shown"),
    [
        ("assets/v1.png", True),
        ("https://x.test/a.png", True),
        ("assets/photo.png", False),
        ("missing.png", False),
    ],
)
def test_pic_keeps_a_source_that_can_be_shown(src: str, shown: bool) -> None:
    """A picture stays an image; another source becomes a placeholder."""
    assert isinstance(pic(src, 0, 0, 10, 10)[0], Image) is shown
