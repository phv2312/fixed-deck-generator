from pathlib import Path

import pytest

from decks.models.slides import Deck, Slide
from decks.repos import Repos
from decks.repos.exceptions import ArtifactCorruptError, DeckMissingError

OLD_DECK = (
    '{"width":1280,"height":720,"revision":2,"theme":"green","palette":{},"font":"x",'
    '"slides":[{"id":"p1","family":"f","kind":"cards","elements":[]}]}'
)


def make_deck(revision: int = 3, html: str = "<section class='slide'></section>") -> Deck:
    return Deck(revision=revision, theme="green", slides=[Slide(id="p1", html=html)])


async def test_get_raises_without_a_deck(repos: Repos) -> None:
    with pytest.raises(DeckMissingError):
        await repos.deck.get()


async def test_find_raises_on_a_corrupt_file(repos: Repos, tmp_path: Path) -> None:
    await repos.deck.save(make_deck())
    next(tmp_path.rglob("deck.json")).write_text("{}")

    with pytest.raises(ArtifactCorruptError):
        await repos.deck.find()


async def test_a_deck_of_elements_is_corrupt(repos: Repos, tmp_path: Path) -> None:
    await repos.deck.save(make_deck())
    next(tmp_path.rglob("deck.json")).write_text(OLD_DECK)

    with pytest.raises(ArtifactCorruptError):
        await repos.deck.get()


async def test_commit_bumps_the_revision(repos: Repos) -> None:
    await repos.deck.save(make_deck())

    revision = await repos.deck.commit(make_deck(html="<section class='slide'>New</section>"))

    assert revision == 4
    assert await repos.deck.get() == make_deck(
        revision=4, html="<section class='slide'>New</section>"
    )


def test_with_slide_replaces_one_slide() -> None:
    deck = make_deck()
    other = Slide(id="p2", html="<section class='slide'></section>")

    assert deck.with_slide(0, other).slides == [other]
    assert deck.slides[0].id == "p1"


def test_index_of_and_position_after_find_a_slide() -> None:
    deck = make_deck()

    assert (deck.index_of("p1"), deck.index_of("p9")) == (0, None)
    assert (deck.position_after(None), deck.position_after("p1")) == (1, 1)
    assert deck.position_after("p9") is None
    assert deck.slide("p1") == deck.slides[0]
    assert deck.slide("p9") is None
