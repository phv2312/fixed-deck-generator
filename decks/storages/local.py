import asyncio
import os
from collections.abc import AsyncIterator, Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from stat import S_ISREG
from uuid import uuid4

from decks.storages.exceptions import (
    InvalidObjectKeyError,
    ObjectNotFoundError,
    StorageUnavailableError,
)
from decks.storages.interface import LocalFileStorage
from decks.storages.models import ObjectInfo, StorageBackend


class LocalStorage(LocalFileStorage):
    """Keep each object as one file under ``root``. It does not keep ``content_type``."""

    KEY = StorageBackend.LOCAL

    def __init__(self, root: Path) -> None:
        self._root = root.resolve()

    async def _read(self, key: str) -> bytes:
        with self._translate_errors(key):
            return await asyncio.to_thread(self._path(key).read_bytes)

    async def _write(self, key: str, data: bytes, content_type: str | None) -> None:
        with self._translate_errors(key):
            await asyncio.to_thread(self._write_atomic, self._path(key), data)

    async def _stat(self, key: str) -> ObjectInfo:
        with self._translate_errors(key):
            result = await asyncio.to_thread(self._path(key).stat)
        if not S_ISREG(result.st_mode):
            raise ObjectNotFoundError(key)
        return self._info(key, result)

    async def _delete(self, key: str) -> None:
        with self._translate_errors(key):
            await asyncio.to_thread(self._unlink, self._path(key))

    async def _list_objects(self, prefix: str) -> AsyncIterator[ObjectInfo]:
        with self._translate_errors(prefix):
            infos = await asyncio.to_thread(self._scan, prefix)
        for info in infos:
            yield info

    def _local_path(self, key: str) -> Path:
        return self._path(key)

    def _path(self, key: str) -> Path:
        path = (self._root / key).resolve()
        if not path.is_relative_to(self._root):
            raise InvalidObjectKeyError(key)
        return path

    def _write_atomic(self, path: Path, data: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        # The name does not include the target name, which can already be at the length limit.
        temporary = path.with_name(f".{uuid4().hex}.tmp")
        try:
            with temporary.open("xb") as file:
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            temporary.replace(path)
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise

    def _unlink(self, path: Path) -> None:
        # A directory, or a path below a file, is not an object. Thus there is nothing to delete.
        if path.is_file():
            path.unlink(missing_ok=True)

    def _scan(self, prefix: str) -> list[ObjectInfo]:
        directory = prefix.rpartition("/")[0]
        start = self._path(directory)
        if not start.is_dir():
            return []
        infos: list[ObjectInfo] = []
        for path in start.rglob("*"):
            key = path.relative_to(self._root).as_posix()
            if not key.startswith(prefix) or any(part.startswith(".") for part in key.split("/")):
                continue
            # A symbolic link can point out of the root.
            if not path.is_file() or not path.resolve().is_relative_to(self._root):
                continue
            try:
                result = path.stat()
            except FileNotFoundError:
                continue  # Another caller deleted the file during the scan.
            infos.append(self._info(key, result))
        return sorted(infos, key=lambda info: info.key)

    def _info(self, key: str, result: os.stat_result) -> ObjectInfo:
        return ObjectInfo(
            key=key,
            size=result.st_size,
            modified_at=datetime.fromtimestamp(result.st_mtime, UTC),
        )

    @contextmanager
    def _translate_errors(self, key: str) -> Generator[None]:
        try:
            yield
        except (FileNotFoundError, IsADirectoryError, NotADirectoryError) as error:
            raise ObjectNotFoundError(key) from error
        except OSError as error:
            raise StorageUnavailableError(self.KEY, key, error.strerror or str(error)) from error
