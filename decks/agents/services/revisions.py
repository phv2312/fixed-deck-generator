"""Save each revision of the built deck: the deck and its build state."""

from dataclasses import dataclass

from decks.agents.exceptions import DeckMissingError
from decks.agents.repos import Repos
from decks.models.build import BuildState
from decks.models.slides import Deck


@dataclass(frozen=True)
class DeckSnapshot:
    """The deck and the build state at one moment, to bring back after a failure."""

    deck: Deck
    state: BuildState


class DeckRevisions:
    """Write the deck of one project. Every change of ``deck.json`` goes through ``commit``.

    A commit gives the deck the next revision and keeps the revision of the build state equal
    to it.
    """

    def __init__(self, repos: Repos) -> None:
        self._repos = repos

    async def load(self) -> Deck:
        """Return the built deck. Raise ``DeckMissingError`` when there is none."""
        deck = await self._repos.deck.load()
        if deck is None:
            raise DeckMissingError
        return deck

    async def commit(
        self, deck: Deck, state: BuildState | None = None, *, edited: str | None = None
    ) -> int:
        """Save ``deck`` with the next revision and return that revision.

        ``state`` is the build state to save with it; by default the stored one. ``edited`` is
        the id of a slide that a person or an element agent changed: its build record is marked
        as edited.
        """
        revision = deck.revision + 1
        await self._repos.deck.save(deck.model_copy(update={"revision": revision}))
        state = state or (await self._repos.project.load_state())
        if edited is not None:
            state = state.with_edited(edited)
        await self._repos.project.save_state(state.model_copy(update={"deck_revision": revision}))
        return revision

    async def snapshot(self, deck: Deck) -> DeckSnapshot:
        """Return what ``restore`` needs to take back every write after this call."""
        return DeckSnapshot(deck=deck, state=await self._repos.project.load_state())

    async def restore(self, snapshot: DeckSnapshot) -> None:
        """Write the deck, its revision and the build state of ``snapshot`` again.

        The revision is not bumped.
        """
        await self._repos.deck.save(snapshot.deck)
        await self._repos.project.save_state(snapshot.state)
