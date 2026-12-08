from pathlib import Path

import pytest

from decks.models.elements import Text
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
