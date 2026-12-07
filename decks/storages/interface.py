from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from pathlib import Path
from typing import ClassVar, Final

from decks.storages.exceptions import InvalidObjectKeyError, ObjectNotFoundError
from decks.storages.models import ObjectInfo, StorageBackend

MAX_KEY_BYTES: Final = 1024


def check_key(key: str) -> str:
    """Return ``key``. Raise ``InvalidObjectKeyError`` when it is not a valid key."""
    segments = key.split("/")
    if (
        len(key.encode()) > MAX_KEY_BYTES
        or "\\" in key
        or any(not segment or segment.startswith(".") for segment in segments)
    ):
        raise InvalidObjectKeyError(key)
    return key


def check_prefix(prefix: str) -> str:
    """Return ``prefix``. Raise ``InvalidObjectKeyError`` when it is not a valid prefix."""
    if prefix:
        check_key(prefix.removesuffix("/"))
    return prefix


class FileStorage(ABC):
    """Keep binary objects under string keys.

    Each public method validates the key, then calls one protected method of the backend.
    Each method raises ``StorageUnavailableError`` for an I/O, network, or permission failure.
    """

    KEY: ClassVar[StorageBackend]

    async def read(self, key: str) -> bytes:
        """Return the bytes of ``key``. Raise ``ObjectNotFoundError`` when it does not exist."""
        return await self._read(check_key(key))

    async def write(self, key: str, data: bytes, *, content_type: str | None = None) -> None:
        """Store ``data`` under ``key``. Replace the old object, if one exists.

        A reader sees the old object or the new object, never a partial object.
        """
        await self._write(check_key(key), data, content_type)

    async def stat(self, key: str) -> ObjectInfo:
        """Return the metadata of ``key``. Raise ``ObjectNotFoundError`` when it does not exist."""
        return await self._stat(check_key(key))

    async def exists(self, key: str) -> bool:
        """Return ``True`` when ``key`` exists."""
        try:
            await self.stat(key)
        except ObjectNotFoundError:
            return False
        return True

    async def delete(self, key: str) -> None:
        """Delete ``key``. Do nothing when it does not exist."""
        await self._delete(check_key(key))

    def list_objects(self, prefix: str = "") -> AsyncIterator[ObjectInfo]:
        """Yield each object whose key starts with ``prefix``, at all depths, in key order."""
        return self._list_objects(check_prefix(prefix))

    @abstractmethod
    async def _read(self, key: str) -> bytes: ...

    @abstractmethod
    async def _write(self, key: str, data: bytes, content_type: str | None) -> None: ...

    @abstractmethod
    async def _stat(self, key: str) -> ObjectInfo: ...

    @abstractmethod
    async def _delete(self, key: str) -> None: ...

    @abstractmethod
    def _list_objects(self, prefix: str) -> AsyncIterator[ObjectInfo]: ...


class LocalFileStorage(FileStorage):
    """A storage whose objects are also files that another program can open."""

    def local_path(self, key: str) -> Path:
        """Return the file of ``key``. The file does not have to exist."""
        return self._local_path(check_key(key))

    @abstractmethod
    def _local_path(self, key: str) -> Path: ...
