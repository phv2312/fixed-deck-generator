from pydantic import BaseModel, ValidationError

from decks.agents.exceptions import ArtifactCorruptError
from decks.storages.exceptions import ObjectNotFoundError
from decks.storages.interface import FileStorage


class ModelRepository[T: BaseModel]:
    def __init__(self, model: type[T], storage: FileStorage, key: str) -> None:
        self._model = model
        self._storage = storage
        self._key = key

    async def load(self) -> T | None:
        try:
            data = await self._storage.read(self._key)
        except ObjectNotFoundError:
            return None
        try:
            return self._model.model_validate_json(data)
        except ValidationError as error:
            raise ArtifactCorruptError(self._key) from error

    async def save(self, value: T) -> None:
        data = value.model_dump_json(indent=2).encode()
        await self._storage.write(self._key, data, content_type="application/json")

    async def delete(self) -> None:
        await self._storage.delete(self._key)
