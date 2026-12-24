import asyncio

from pydantic import ValidationError

from decks.models.build import Phase
from decks.models.slides import Deck
from decks.repos.exceptions import ArtifactCorruptError, DeckMissingError
from decks.storages.exceptions import ObjectNotFoundError
from decks.storages.interface import FileStorage


class DeckRepository:
    def __init__(self, storage: FileStorage, key: str, lock: asyncio.Lock | None = None) -> None:
        self._storage = storage
        self._key = key
        # Writers and the editor read the deck before they write it: hold this around both.
        self.lock = lock or asyncio.Lock()

    async def get(self) -> Deck:
        deck = await self.find()
        if deck is None:
            raise DeckMissingError
        return deck

    async def find(self) -> Deck | None:
        try:
            data = await self._storage.read(self._key)
        except ObjectNotFoundError:
            return None
        try:
            return Deck.model_validate_json(data)
        except ValidationError as error:
            raise ArtifactCorruptError(self._key) from error

    async def resting_phase(self) -> Phase:
        """The phase of an approved project while no run builds its deck."""
        return "generated" if await self.find() else "approved"

    async def commit(self, deck: Deck) -> int:
        """Save the deck with the next revision number and return that number."""
        revision = deck.revision + 1
        await self.save(deck.model_copy(update={"revision": revision}))
        return revision

    async def save(self, deck: Deck) -> None:
        data = deck.model_dump_json(indent=2).encode()
        await self._storage.write(self._key, data, content_type="application/json")
