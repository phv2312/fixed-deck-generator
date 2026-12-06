# File storages

A file storage keeps binary objects under string keys. One interface, `FileStorage`, has one backend for each target: `LocalStorage` for the local disk and `S3Storage` for Amazon S3 or an S3-compatible server.

A file storage is a strategy (see [../strategy.md](../strategy.md)) and the store layer of a repository (see [../repository.md](../repository.md)). The settings select one backend. Services and repositories depend only on `FileStorage`.

| File | Contains |
|---|---|
| [interface.md](./interface.md) | The keys, the models, the errors, and the `FileStorage` base class. |
| [local.md](./local.md) | `LocalStorage`: files under one root directory. |
| [s3.md](./s3.md) | `S3Storage`: objects in one S3 bucket, and the Container wiring. |

## Use it when

- Code reads or writes files that must survive a restart, for example uploads, rendered slides, or exported decks.
- The deployment target can change between the local disk and object storage.

Do not use it for temporary files that one process creates and deletes. Use `tempfile` for them.

## Layout

```
<app>/
  storages/
    models.py      # StorageBackend, ObjectInfo
    exceptions.py  # StorageError and its subclasses
    base.py        # check_key, check_prefix, FileStorage
    local.py       # LocalStorage
    s3.py          # S3Storage
```

Only `container.py` imports `local.py` and `s3.py`. Other code imports `base.py`, `models.py`, and `exceptions.py`.

## Rules

- A storage does raw I/O only. It knows keys and bytes. It does not know domain models.
- A repository builds the keys, for example `f"decks/{deck_id}/slides/{index}.png"`. A service never builds a key.
- The key space is flat. There are no folders. A `/` in a key is only a character. `list_objects(prefix)` returns each object under the prefix, at all depths.
- Put a method in `FileStorage` only when every backend can do it. A backend never raises `NotImplementedError`.
- Each backend converts only its own error types into storage errors. Do not catch `Exception`. A bug must not look like a storage failure.
- Each backend keeps one client for the life of the process. Do not open a client for each call.
- Do not add a sync copy of the interface. The storage is async. A sync caller is an entry point and uses `asyncio.run`.

## Capabilities of one backend

Some operations exist on only one backend, for example a presigned URL on S3. Do not add them to `FileStorage`.

1. Define a second small base class for the capability, for example `UrlSigner`.
2. Implement it on each backend that can do it. Give another implementation to the other targets, for example a signed route of the app for local disk.
3. The Container gives this object to the service as a separate collaborator.

## Tests

Write one contract test suite. Run it against each backend.

- Parametrize one `storage` fixture over `StorageBackend`. The test of each member then proves that the backend exists.
- Test `LocalStorage` in `tmp_path`.
- Test `S3Storage` against `moto` in server mode, or against MinIO. Give the `endpoint_url` of the server to the client. Do not mock the S3 client.
- Test the key rules: an empty key, a leading `/`, a trailing `/`, `..`, a hidden segment, and a backslash.
- Test that `LocalStorage` refuses a symbolic link that points out of the root.
- Test a repository with an autospec mock of `FileStorage`. See [../../testing.md](../../testing.md).

```python
@pytest.fixture(params=list(StorageBackend))
async def storage(
    request: pytest.FixtureRequest, tmp_path: Path, s3_client: S3Client
) -> FileStorage:
    """Return an empty storage of each backend."""
    match request.param:
        case StorageBackend.LOCAL:
            return LocalStorage(tmp_path)
        case StorageBackend.S3:
            return S3Storage(s3_client, bucket="test", prefix=tmp_path.name)


async def test_read_returns_written_bytes(storage: FileStorage) -> None:
    """Test that ``read`` returns the bytes that ``write`` stored."""
    await storage.write("decks/d-1/slide.png", b"png")
    assert await storage.read("decks/d-1/slide.png") == b"png"
```

## Checklist

- [ ] Do services and repositories depend only on `FileStorage`?
- [ ] Does the repository build the keys, and does `check_key` validate them?
- [ ] Does each backend convert only its own errors into storage errors?
- [ ] Does the Container create one backend from the settings, and close its client?
- [ ] Does the contract test suite run against each `StorageBackend` member?
