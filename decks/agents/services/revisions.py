"""Save each revision of the built deck: the deck and its build state."""

from dataclasses import dataclass

from decks.agents.exceptions import DeckMissingError
from decks.models.build import BuildState
from decks.models.slides import Deck
from decks.repos import Repos


@dataclass(frozen=True)
class DeckSnapshot:
    deck: Deck
    state: BuildState


class DeckRevisions:
    def __init__(self, repos: Repos) -> None:
        self._repos = repos

    async def load(self) -> Deck:
        deck = await self._repos.deck.load()
        if deck is None:
            raise DeckMissingError
        return deck

    async def commit(
        self, deck: Deck, state: BuildState | None = None, *, edited: str | None = None
    ) -> int:
        revision = deck.revision + 1
        await self._repos.deck.save(deck.model_copy(update={"revision": revision}))
        state = state or (await self._repos.project.load_state())
        if edited is not None:
            state = state.with_edited(edited)
        await self._repos.project.save_state(state.model_copy(update={"deck_revision": revision}))
        return revision

    async def snapshot(self, deck: Deck) -> DeckSnapshot:
        return DeckSnapshot(deck=deck, state=await self._repos.project.load_state())

    async def restore(self, snapshot: DeckSnapshot) -> None:
        await self._repos.deck.save(snapshot.deck)
        await self._repos.project.save_state(snapshot.state)
