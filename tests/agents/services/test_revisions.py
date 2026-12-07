import pytest

from decks.agents.exceptions import DeckMissingError
from decks.agents.services.revisions import DeckRevisions
from decks.models.build import BuildState, BuiltSlide
from decks.models.elements import Text
from decks.models.slides import Deck, Slide
from decks.models.theme import FONT, THEMES
from decks.repos import Repos


def make_deck(revision: int = 3, text: str = "Title") -> Deck:
    """Return a deck with one slide ``p1`` that holds one text."""
    title = Text(id="t1", x=64, y=40, w=1152, h=60, text=text)
    slide = Slide(id="p1", family="layout", kind="content", elements=[title])
    palette = THEMES["green"]
    return Deck(revision=revision, theme="green", palette=palette, font=FONT, slides=[slide])


@pytest.fixture
async def built(repos: Repos) -> Repos:
    """Repos whose state has a build record of slide ``p1``."""
    record = BuiltSlide(content_hash="h", revision=3)
    await repos.project.save_state(BuildState(deck_revision=3, built={"p1": record}))
    await repos.deck.save(make_deck())
    return repos


async def test_load_raises_without_a_deck(repos: Repos) -> None:
    """Test that a project without a deck gives ``DeckMissingError``."""
    with pytest.raises(DeckMissingError):
        await DeckRevisions(repos).load()


async def test_commit_bumps_the_revision_of_deck_and_state(built: Repos) -> None:
    """Test that a commit saves the next revision in the deck and in the build state."""
    revision = await DeckRevisions(built).commit(make_deck(text="New"))

    assert revision == 4
    assert await built.deck.load() == make_deck(revision=4, text="New")
    state = await built.project.load_state()
    assert state.deck_revision == 4
    assert state.built["p1"].edited is False


async def test_commit_marks_the_edited_slide(built: Repos) -> None:
    """Test that ``edited`` marks the build record of that slide only."""
    await DeckRevisions(built).commit(make_deck(), edited="p1")

    assert (await built.project.load_state()).built["p1"].edited is True


async def test_commit_saves_the_given_state(built: Repos) -> None:
    """Test that a given state is saved, with the new revision."""
    await DeckRevisions(built).commit(make_deck(), BuildState(phase="generated"))

    state = await built.project.load_state()
    assert (state.phase, state.deck_revision, state.built) == ("generated", 4, {})


async def test_restore_brings_back_the_snapshot(built: Repos) -> None:
    """Test that ``restore`` takes back a commit, revision included."""
    revisions = DeckRevisions(built)
    deck = await revisions.load()
    snapshot = await revisions.snapshot(deck)
    await revisions.commit(make_deck(text="New"), edited="p1")

    await revisions.restore(snapshot)

    assert await built.deck.load() == deck
    state = await built.project.load_state()
    assert (state.deck_revision, state.built["p1"].edited) == (3, False)


def test_with_edited_ignores_a_slide_without_record() -> None:
    """Test that a slide that was never built leaves the state as it is."""
    state = BuildState()

    assert state.with_edited("p9") is state


def test_with_slide_replaces_one_slide() -> None:
    """Test that ``with_slide`` returns a copy and leaves the deck as it was."""
    deck = make_deck()
    other = Slide(id="p2", family="layout", kind="content", elements=[])

    assert deck.with_slide(0, other).slides == [other]
    assert deck.slides[0].id == "p1"
