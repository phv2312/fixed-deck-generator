import json
from typing import Final

from decks.models.chat import Item
from decks.storages.exceptions import ObjectNotFoundError
from decks.storages.interface import FileStorage

CHAT_FILE: Final[str] = "chat.json"


class ChatRepository:
    """The items of the chat of a project. It is a ``Session``."""

    def __init__(self, session_id: str, storage: FileStorage) -> None:
        self.session_id = session_id
        self._storage = storage

    async def _read(self) -> list[Item]:
        try:
            data = await self._storage.read(CHAT_FILE)
        except ObjectNotFoundError:
            return []
        return json.loads(data)

    async def _write(self, items: list[Item]) -> None:
        await self._storage.write(
            CHAT_FILE,
            json.dumps(items, ensure_ascii=False).encode(),
        )

    async def get_items(self, limit: int | None = None) -> list[Item]:
        items = await self._read()
        return items if limit is None else items[-limit:] if limit > 0 else []

    async def add_items(self, items: list[Item]) -> None:
        await self._write([*await self._read(), *items])

    async def clear_session(self) -> None:
        await self._storage.delete(CHAT_FILE)
