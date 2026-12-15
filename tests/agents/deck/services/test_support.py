from pathlib import Path
from unittest.mock import create_autospec

import pytest

from decks.agents.deck.models import FewShot
from decks.agents.deck.services.checker import SlideChecker
from decks.agents.deck.services.examples import FewShotLibrary
from decks.agents.deck.services.images import SlideImages
from decks.agents.deck.services.placeholder import SlidePlaceholder
from decks.models.upload import UploadManifest
from decks.repos.assets import AssetRepository
from decks.slides.measure import LayoutMeasurer
from decks.slides.models import Issue, SlideHtml
from decks.storages.local import LocalStorage
from tests.agents.deck.conftest import SECTION


@pytest.mark.parametrize("example", FewShotLibrary().load(), ids=lambda e: e.name)
def test_every_example_holds_one_section(example: FewShot) -> None:
    assert SlideHtml.parse(example.html).text.startswith("<section")


def test_the_library_loads_the_five_examples() -> None:
    assert [e.name for e in FewShotLibrary().load()] == list(FewShotLibrary.ORDER)


def test_the_placeholder_is_one_section_and_escapes_its_text() -> None:
    html = SlidePlaceholder.html("A <b> & B", "x < y")

    assert "<b>" not in html
    assert "&lt;b&gt;" in html
    assert SlideHtml.parse(html).text.startswith("<section")


async def test_images_become_data_uris_and_missing_ones_are_left_out(tmp_path: Path) -> None:
    assets = AssetRepository(LocalStorage(tmp_path))
    upload = UploadManifest(
        id="u1",
        path=assets.upload_path("u1", "image/png"),
        alt="a",
        name="a.png",
        mime="image/png",
        width=1,
        height=1,
    )
    await assets.save_upload(upload, b"png")

    found = await SlideImages(assets).uris(["u1.png", "u2.png", "x.svg"])

    assert found == {"u1.png": "data:image/png;base64,cG5n"}


async def test_a_slide_gets_the_layout_issues() -> None:
    measurer = create_autospec(LayoutMeasurer, instance=True)
    layout = Issue(code="text-overflow", message="cut")
    measurer.measure.return_value = [[layout]]

    issues = await SlideChecker(measurer).check(SlideHtml(text=SECTION), "green")

    assert issues == [layout]


async def test_check_all_pairs_each_slide_with_its_issues() -> None:
    measurer = create_autospec(LayoutMeasurer, instance=True)
    layout = Issue(code="text-overflow", message="cut")
    measurer.measure.return_value = [[], [layout]]
    checker = SlideChecker(measurer)

    found = await checker.check_all([SlideHtml(text=SECTION), SlideHtml(text=SECTION)], "green")

    assert found == [[], [layout]]
    assert await checker.check_all([], "green") == []
