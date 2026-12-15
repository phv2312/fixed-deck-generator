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
from decks.slides.validator import SlideValidator
from decks.storages.local import LocalStorage
from tests.agents.deck.conftest import BAD, SECTION

VALIDATOR = SlideValidator()


@pytest.mark.parametrize("example", FewShotLibrary().load(), ids=lambda e: e.name)
def test_every_example_obeys_the_contract_it_teaches(example: FewShot) -> None:
    errors = [i for i in VALIDATOR.check(SlideHtml(text=example.html)) if i.is_error]

    assert errors == []


def test_the_library_loads_the_five_examples() -> None:
    assert [e.name for e in FewShotLibrary().load()] == list(FewShotLibrary.ORDER)


def test_the_placeholder_is_a_valid_slide_and_escapes_its_text() -> None:
    html = SlidePlaceholder.html("A <b> & B", "x < y")

    assert "<b>" not in html
    assert VALIDATOR.check(SlideHtml(text=html)) == []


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


async def test_chrome_is_not_asked_when_the_static_rules_fail() -> None:
    measurer = create_autospec(LayoutMeasurer, instance=True)
    checker = SlideChecker(VALIDATOR, measurer)

    issues = await checker.check(SlideHtml(text=BAD), "green")

    assert any(i.is_error for i in issues)
    measurer.measure.assert_not_called()


async def test_a_clean_slide_adds_the_layout_issues() -> None:
    measurer = create_autospec(LayoutMeasurer, instance=True)
    layout = Issue(code="text-overflow", message="cut")
    measurer.measure.return_value = [[layout]]

    issues = await SlideChecker(VALIDATOR, measurer).check(SlideHtml(text=SECTION), "green")

    assert issues == [layout]


async def test_check_all_pairs_each_slide_with_its_issues() -> None:
    measurer = create_autospec(LayoutMeasurer, instance=True)
    layout = Issue(code="text-overflow", message="cut")
    measurer.measure.return_value = [[], [layout]]
    checker = SlideChecker(VALIDATOR, measurer)

    found = await checker.check_all([SlideHtml(text=SECTION), SlideHtml(text=SECTION)], "green")

    assert found == [[], [layout]]
    assert await checker.check_all([], "green") == []
