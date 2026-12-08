from pydantic import ValidationError

from decks.models.slides import Deck
from decks.repos.exceptions import ArtifactCorruptError, DeckMissingError
from decks.storages.exceptions import ObjectNotFoundError
from decks.storages.interface import FileStorage


class DeckRepository:
    def __init__(self, storage: FileStorage, key: str) -> None:
        self._storage = storage
        self._key = key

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

    async def save(self, deck: Deck) -> None:
        data = deck.model_dump_json(indent=2).encode()
        await self._storage.write(self._key, data, content_type="application/json")
