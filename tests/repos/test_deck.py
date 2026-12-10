from pathlib import Path

import pytest

from decks.models.elements import Text
from decks.models.plan import Plan
from decks.models.slides import Deck, Slide
from decks.models.theme import FONT, THEMES
from decks.repos import Repos
from decks.repos.exceptions import ArtifactCorruptError, DeckMissingError


def make_deck(revision: int = 3, text: str = "Title") -> Deck:
    title = Text(id="t1", x=64, y=40, w=1152, h=60, text=text)
    slide = Slide(id="p1", family="layout", kind="content", elements=[title])
    palette = THEMES["green"]
    return Deck(revision=revision, theme="green", palette=palette, font=FONT, slides=[slide])


async def test_get_raises_without_a_deck(repos: Repos) -> None:
    with pytest.raises(DeckMissingError):
        await repos.deck.get()


async def test_find_raises_on_a_corrupt_file(repos: Repos, tmp_path: Path) -> None:
    await repos.deck.save(make_deck())
    next(tmp_path.rglob("deck.json")).write_text("{}")

    with pytest.raises(ArtifactCorruptError):
        await repos.deck.find()


async def test_commit_bumps_the_revision(repos: Repos) -> None:
    await repos.deck.save(make_deck())

    revision = await repos.deck.commit(make_deck(text="New"))

    assert revision == 4
    assert await repos.deck.get() == make_deck(revision=4, text="New")


def test_with_slide_replaces_one_slide() -> None:
    deck = make_deck()
    other = Slide(id="p2", family="layout", kind="content", elements=[])

    assert deck.with_slide(0, other).slides == [other]
    assert deck.slides[0].id == "p1"


def test_from_plan_takes_the_theme_and_numbers_the_slides() -> None:
    slide = Slide(id="p1", family="layout", kind="content", elements=[])

    deck = Deck.from_plan(Plan(theme="orange"), [slide], revision=2)

    assert (deck.revision, deck.theme, deck.palette) == (2, "orange", THEMES["orange"])
    assert [s.id for s in deck.slides] == ["p1"]


def test_index_of_and_position_after_find_a_slide() -> None:
    deck = make_deck()

    assert (deck.index_of("p1"), deck.index_of("p9")) == (0, None)
    assert (deck.position_after(None), deck.position_after("p1")) == (1, 1)
    assert deck.position_after("p9") is None
