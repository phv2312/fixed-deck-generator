# Storage interface

This file defines the contract that each backend obeys. See [README.md](./README.md) for when to use a storage.

The examples omit imports.

## Keys

A key identifies one object. A valid key obeys all these rules:

- It is not empty, and its UTF-8 encoding has 1024 bytes or less. This is the S3 limit.
- It uses `/` as the separator. It contains no `\`.
- No segment is empty. Thus a key does not start or end with `/`, and does not contain `//`.
- No segment starts with `.`. This refuses `.` and `..`, and it reserves hidden names for the backends.

A prefix is the empty string, or a valid key followed by an optional `/`.

```python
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
```

`check_key` and `check_prefix` take only a `str`. Thus they are pure utilities, not methods. See [../../oop.md](../../oop.md).

## Models

Put the models in `storages/models.py`.

```python
class StorageBackend(StrEnum):
    LOCAL = "local"
    S3 = "s3"


@dataclass(frozen=True, slots=True)
class ObjectInfo:
    """Metadata of one stored object."""

    key: str
    size: int
    modified_at: datetime
```

`modified_at` is always aware and in UTC.

## Errors

Put the errors in `storages/exceptions.py`. They extend `AppError`. See [../../modular-design.md](../../modular-design.md).

```python
@dataclass(eq=False)
class StorageError(AppError):
    """Base class of storage errors."""


@dataclass(eq=False)
class InvalidObjectKeyError(StorageError):
    TEMPLATE = "invalid object key: {key!r}"
    key: str


@dataclass(eq=False)
class ObjectNotFoundError(StorageError):
    TEMPLATE = "object not found: {key}"
    key: str


@dataclass(eq=False)
class StorageUnavailableError(StorageError):
    TEMPLATE = "storage {backend} failed on {key}: {reason}"
    backend: str
    key: str
    reason: str
```

A repository converts `ObjectNotFoundError` into its own feature error, for example `DeckNotFoundError`.

## Base class

Put `FileStorage` in `storages/base.py`. It uses the template method pattern:

- Each public method is concrete. It validates the key, then calls one protected abstract method.
- A backend implements only the protected methods. It gets keys that are already valid.

```python
class FileStorage(ABC):
    """Keep binary objects under string keys."""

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
```

### Contract

Each backend obeys these rules. The contract test suite checks them.

| Method | Rule |
|---|---|
| `read`, `stat` | Raise `ObjectNotFoundError` when the key does not exist. |
| `write` | Create the missing parents. Replace an old object. A write is atomic. |
| `delete` | Is idempotent. A missing key is not an error. |
| `list_objects` | Returns objects only, in ascending key order. A prefix is a string match, not a folder: `decks/d-1` also matches `decks/d-10/a.png`. |
| All | Raise `StorageUnavailableError` for an I/O, network, or permission failure. |

The interface reads and writes `bytes`. Add stream methods only when objects are too large for memory, for example larger than 100 MB.
