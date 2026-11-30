"""Save each revision of the built deck: the deck, its build state and its undo history."""

from dataclasses import dataclass

from decks.agents.exceptions import DeckMissingError
from decks.agents.repos import Repos
from decks.models.build import BuildState
from decks.models.history import DeckHistory
from decks.models.slides import Deck


@dataclass(frozen=True)
class DeckSnapshot:
    """The deck, the history and the build state at one moment, to bring back after a failure."""

    deck: Deck
    history: DeckHistory | None
    state: BuildState


class DeckRevisions:
    """Write the deck of one project. Every change of ``deck.json`` goes through ``commit``.

    A commit gives the deck the next revision and keeps the revision of the build state equal
    to it. The caller holds the write lock of the project.
    """

    def __init__(self, repos: Repos) -> None:
        self._repos = repos

    def load(self) -> Deck:
        """Return the built deck. Raise ``DeckMissingError`` when there is none."""
        deck = self._repos.deck.load()
        if deck is None:
            raise DeckMissingError
        return deck

    def commit(
        self, deck: Deck, state: BuildState | None = None, *, edited: str | None = None
    ) -> int:
        """Save ``deck`` with the next revision and return that revision.

        ``state`` is the build state to save with it; by default the stored one. ``edited`` is
        the id of a slide that a person or an element agent changed: its build record is marked
        as edited.
        """
        revision = deck.revision + 1
        self._repos.deck.save(deck.model_copy(update={"revision": revision}))
        state = state or self._repos.project.load_state()
        if edited is not None:
            state = state.with_edited(edited)
        self._repos.project.save_state(state.model_copy(update={"deck_revision": revision}))
        return revision

    def history(self) -> DeckHistory:
        """Return the undo history. A deck that was never edited has an empty one."""
        return self._repos.history.load() or DeckHistory()

    def save_history(self, history: DeckHistory) -> None:
        """Write the undo history."""
        self._repos.history.save(history)

    def record(self, deck: Deck) -> DeckHistory:
        """Add ``deck`` as one undo step before an edit, and return the new history."""
        history = self.history().recorded(deck)
        self.save_history(history)
        return history

    def snapshot(self, deck: Deck) -> DeckSnapshot:
        """Return what ``restore`` needs to undo every write after this call."""
        return DeckSnapshot(
            deck=deck, history=self._repos.history.load(), state=self._repos.project.load_state()
        )

    def restore(self, snapshot: DeckSnapshot) -> None:
        """Write the deck, its revision, the history and the build state of ``snapshot`` again.

        The revision is not bumped: the locks keep every client from seeing the revisions in
        between, so the revision of the client stays the right one for its next edit.
        """
        self.save_history(snapshot.history or DeckHistory())
        self._repos.deck.save(snapshot.deck)
        self._repos.project.save_state(snapshot.state)
