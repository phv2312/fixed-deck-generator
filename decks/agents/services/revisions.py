from dataclasses import dataclass

from decks.models.build import BuildState
from decks.models.slides import Deck
from decks.repos import DeckRepository, ProjectRepository


@dataclass(frozen=True)
class DeckSnapshot:
    deck: Deck
    state: BuildState


class DeckRevisions:
    def __init__(self, deck: DeckRepository, project: ProjectRepository) -> None:
        self._deck = deck
        self._project = project

    async def commit(
        self, deck: Deck, state: BuildState | None = None, *, edited: str | None = None
    ) -> int:
        revision = deck.revision + 1
        await self._deck.save(deck.model_copy(update={"revision": revision}))
        state = state or (await self._project.load_state())
        if edited is not None:
            state = state.with_edited(edited)
        await self._project.save_state(state)
        return revision

    async def snapshot(self, deck: Deck) -> DeckSnapshot:
        return DeckSnapshot(deck=deck, state=await self._project.load_state())

    async def restore(self, snapshot: DeckSnapshot) -> None:
        await self._deck.save(snapshot.deck)
        await self._project.save_state(snapshot.state)
