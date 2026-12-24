import asyncio
import dataclasses
from collections.abc import Sequence
from typing import Final

from pydantic import BaseModel, ConfigDict
from pydantic_ai.conversation_store import (
    ConversationConflict,
    ConversationEntry,
    ConversationRecord,
    ConversationStore,
)

from decks.storages.exceptions import ObjectNotFoundError
from decks.storages.interface import FileStorage

CONVERSATION_FILE: Final[str] = "conversation.json"


class ConversationDocument(BaseModel):
    """Everything that the store keeps for one project, in one file."""

    # Pictures in a message are bytes.
    model_config = ConfigDict(ser_json_bytes="base64", val_json_bytes="base64")

    record: ConversationRecord | None = None
    entries: dict[str, ConversationEntry] = {}

    def history(self, head_id: str | None, limit: int | None) -> list[ConversationEntry]:
        """The entries up to ``head_id``, oldest first, or only the newest ``limit`` of them."""
        found: list[ConversationEntry] = []
        while head_id is not None and (limit is None or len(found) < limit):
            entry = self.entries[head_id]
            found.append(entry)
            head_id = entry.parent_id
        return found[::-1]


class ConversationRepository(ConversationStore):
    """The one conversation of a project. Its id is the id of the project.

    One write of one file keeps the record and its entries together. The lock of the project
    keeps two processes from writing at once; ``_lock`` does so for two writes of this object.
    """

    def __init__(self, storage: FileStorage) -> None:
        self._storage = storage
        self._lock = asyncio.Lock()

    async def read_record(self, conversation_id: str) -> ConversationRecord | None:
        record = (await self._read_document()).record
        return record if record and record.conversation_id == conversation_id else None

    async def read_records(
        self, *, scope: str | None = None, limit: int | None = None
    ) -> Sequence[ConversationRecord]:
        record = (await self._read_document()).record
        found = [record] if record and (scope is None or record.scope == scope) else []
        return found[:limit]

    async def read_entry(self, entry_id: str) -> ConversationEntry:
        return (await self._read_document()).entries[entry_id]

    async def read_history(
        self, head_id: str | None, *, limit: int | None = None
    ) -> list[ConversationEntry]:
        # One read of the file, not one for each entry.
        return (await self._read_document()).history(head_id, limit)

    async def write_record(
        self,
        record: ConversationRecord,
        *,
        new_entries: Sequence[ConversationEntry] = (),
        expected_revision: str | None,
    ) -> None:
        async with self._lock:
            document = await self._read_document()
            stored = document.record
            if (stored.revision if stored else None) != expected_revision:
                raise ConversationConflict(record.conversation_id)
            if stored:
                record = dataclasses.replace(record, title=stored.title, metadata=stored.metadata)
            entries = document.entries | {entry.id: entry for entry in new_entries}
            await self._write_document(ConversationDocument(record=record, entries=entries))

    async def delete_record(self, conversation_id: str, *, expected_revision: str) -> None:
        async with self._lock:
            record = await self.read_record(conversation_id)
            if record is None or record.revision != expected_revision:
                raise ConversationConflict(conversation_id)
            await self._storage.delete(CONVERSATION_FILE)

    async def _read_document(self) -> ConversationDocument:
        try:
            data = await self._storage.read(CONVERSATION_FILE)
        except ObjectNotFoundError:
            return ConversationDocument()
        return ConversationDocument.model_validate_json(data)

    async def _write_document(self, document: ConversationDocument) -> None:
        await self._storage.write(CONVERSATION_FILE, document.model_dump_json().encode())
