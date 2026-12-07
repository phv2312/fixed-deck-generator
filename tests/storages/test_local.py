from datetime import UTC
from pathlib import Path

import pytest

from decks.storages.exceptions import (
    InvalidObjectKeyError,
    ObjectNotFoundError,
    StorageUnavailableError,
)
from decks.storages.interface import FileStorage
from decks.storages.local import LocalStorage


@pytest.fixture
def storage(tmp_path: Path) -> FileStorage:
    """Return an empty local storage."""
    return LocalStorage(tmp_path / "root")


async def keys(storage: FileStorage, prefix: str = "") -> list[str]:
    """Return the keys under ``prefix``."""
    return [info.key async for info in storage.list_objects(prefix)]


async def test_write_replaces_and_read_returns_bytes(storage: FileStorage) -> None:
    """Test that the last write wins and leaves no temporary file."""
    await storage.write("decks/d-1/slide.png", b"old")
    await storage.write("decks/d-1/slide.png", b"new")

    assert await storage.read("decks/d-1/slide.png") == b"new"
    assert await keys(storage) == ["decks/d-1/slide.png"]


async def test_stat_returns_size_and_utc_time(storage: FileStorage) -> None:
    """Test the metadata of one object."""
    await storage.write("a.bin", b"123")

    info = await storage.stat("a.bin")

    assert (info.key, info.size, info.modified_at.tzinfo) == ("a.bin", 3, UTC)


@pytest.mark.parametrize(("key",), [("missing",), ("dir",), ("dir/file/below",)])
async def test_missing_object(storage: FileStorage, key: str) -> None:
    """Test that a missing key, a directory, and a path below a file are not objects."""
    await storage.write("dir/file", b"x")

    with pytest.raises(ObjectNotFoundError):
        await storage.read(key)
    with pytest.raises(ObjectNotFoundError):
        await storage.stat(key)
    assert not await storage.exists(key)
    await storage.delete(key)
    assert await keys(storage) == ["dir/file"]


async def test_delete_removes_object(storage: FileStorage) -> None:
    """Test that ``delete`` removes the object and can run again."""
    await storage.write("a", b"x")

    await storage.delete("a")
    await storage.delete("a")

    assert not await storage.exists("a")


async def test_list_matches_string_prefix_in_key_order(storage: FileStorage) -> None:
    """Test that a prefix is a string match at all depths."""
    for key in ("decks/d-10/a", "decks/d-1/b/c", "decks/d-1/a", "other"):
        await storage.write(key, b"x")

    assert await keys(storage, "decks/d-1") == ["decks/d-1/a", "decks/d-1/b/c", "decks/d-10/a"]
    assert await keys(storage, "decks/d-1/") == ["decks/d-1/a", "decks/d-1/b/c"]
    assert await keys(storage, "none/") == []


@pytest.mark.parametrize(
    ("key",), [("",), ("/a",), ("a/",), ("a//b",), ("../a",), (".hidden",), ("a\\b",)]
)
async def test_invalid_key_is_refused(storage: FileStorage, key: str) -> None:
    """Test the key rules."""
    with pytest.raises(InvalidObjectKeyError):
        await storage.write(key, b"x")


async def test_symlink_out_of_root_is_refused(storage: FileStorage, tmp_path: Path) -> None:
    """Test that a symbolic link cannot give access to a file outside the root."""
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret").write_bytes(b"secret")
    await storage.write("a", b"x")
    (tmp_path / "root" / "dir-link").symlink_to(outside)
    (tmp_path / "root" / "file-link").symlink_to(outside / "secret")

    for key in ("dir-link/secret", "file-link"):
        with pytest.raises(InvalidObjectKeyError):
            await storage.read(key)
    with pytest.raises(InvalidObjectKeyError):
        await keys(storage, "dir-link/")
    assert await keys(storage) == ["a"]


async def test_io_failure_is_storage_unavailable(storage: FileStorage) -> None:
    """Test that another ``OSError`` becomes ``StorageUnavailableError``."""
    await storage.write("file", b"x")

    with pytest.raises(StorageUnavailableError):
        await storage.write("file/below", b"x")


async def test_long_file_name_can_be_written(storage: FileStorage) -> None:
    """Test that the temporary file does not make a valid name too long."""
    await storage.write("a" * 255, b"x")

    assert await storage.read("a" * 255) == b"x"
