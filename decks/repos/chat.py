import json
from typing import Final, cast

from agents.items import TResponseInputItem
from agents.memory import SessionABC, SessionSettings

from decks.storages.exceptions import ObjectNotFoundError
from decks.storages.interface import FileStorage

CHAT_FILE: Final[str] = "chat.json"


class ChatRepository(SessionABC):
    session_settings: SessionSettings | None = None

    def __init__(self, session_id: str, storage: FileStorage) -> None:
        self.session_id = session_id
        self._storage = storage

    async def _read(self) -> list[TResponseInputItem]:
        try:
            data = await self._storage.read(CHAT_FILE)
        except ObjectNotFoundError:
            return []
        return cast(list[TResponseInputItem], json.loads(data))

    async def _write(self, items: list[TResponseInputItem]) -> None:
        await self._storage.write(
            CHAT_FILE,
            json.dumps(items, ensure_ascii=False).encode(),
        )

    async def get_items(self, limit: int | None = None) -> list[TResponseInputItem]:
        items = await self._read()
        return items if limit is None else items[-limit:] if limit > 0 else []

    async def add_items(self, items: list[TResponseInputItem]) -> None:
        await self._write([*await self._read(), *items])

    async def pop_item(self) -> TResponseInputItem | None:
        items = await self._read()
        if not items:
            return None
        last = items.pop()
        await self._write(items)
        return last

    async def clear_session(self) -> None:
        await self._storage.delete(CHAT_FILE)
