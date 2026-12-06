# LocalStorage

`LocalStorage` keeps each object as one file under one root directory. Use it for development, for tests, and for a deployment on one machine.

The examples omit imports.

## Rules

- The Container gives the root directory to the constructor. The constructor resolves it to an absolute path.
- The key `decks/d-1/slide.png` is the file `<root>/decks/d-1/slide.png`.
- Resolve each path, then check that it is inside the root. `check_key` refuses `..`, but a symbolic link can still point out of the root.
- Run each blocking file call with `asyncio.to_thread`. See [../../coding-style.md](../../coding-style.md).
- Write to a hidden temporary file in the same directory, then rename it onto the target. A rename in one file system is atomic. Keys cannot start with `.`, so a temporary file is never a key.
- Convert only `OSError` and its subclasses. A missing file or a directory is `ObjectNotFoundError`. Each other `OSError` is `StorageUnavailableError`.
- `LocalStorage` does not keep `content_type`. When the app serves a local file, it gets the type from the file extension with `mimetypes`.
- `delete` does not remove empty directories. They are not objects, so `list_objects` ignores them.

## Example

```python
class LocalStorage(FileStorage):
    """Keep each object as one file under ``root``."""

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
            path = self._path(key)
            result = await asyncio.to_thread(path.stat)
        if not S_ISREG(result.st_mode):
            raise ObjectNotFoundError(key)
        return ObjectInfo(
            key=key,
            size=result.st_size,
            modified_at=datetime.fromtimestamp(result.st_mtime, UTC),
        )

    async def _delete(self, key: str) -> None:
        with self._translate_errors(key):
            await asyncio.to_thread(self._path(key).unlink, missing_ok=True)

    async def _list_objects(self, prefix: str) -> AsyncIterator[ObjectInfo]:
        with self._translate_errors(prefix):
            infos = await asyncio.to_thread(self._scan, prefix)
        for info in infos:
            yield info

    def _path(self, key: str) -> Path:
        path = (self._root / key).resolve()
        if not path.is_relative_to(self._root):
            raise InvalidObjectKeyError(key)
        return path

    def _write_atomic(self, path: Path, data: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
        try:
            with temporary.open("xb") as file:
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            temporary.replace(path)
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise

    def _scan(self, prefix: str) -> list[ObjectInfo]:
        start = self._root / prefix.rpartition("/")[0]
        if not start.is_dir():
            return []
        infos: list[ObjectInfo] = []
        for path in start.rglob("*"):
            key = path.relative_to(self._root).as_posix()
            if not key.startswith(prefix) or not path.is_file():
                continue
            if any(segment.startswith(".") for segment in key.split("/")):
                continue
            result = path.stat()
            infos.append(
                ObjectInfo(
                    key=key,
                    size=result.st_size,
                    modified_at=datetime.fromtimestamp(result.st_mtime, UTC),
                )
            )
        return sorted(infos, key=lambda info: info.key)

    @contextmanager
    def _translate_errors(self, key: str) -> Iterator[None]:
        try:
            yield
        except (FileNotFoundError, IsADirectoryError, NotADirectoryError) as error:
            raise ObjectNotFoundError(key) from error
        except OSError as error:
            raise StorageUnavailableError(self.KEY, key, error.strerror or str(error)) from error
```

`_scan` reads the whole list into memory. This is correct for thousands of files. When a root has more files, yield the paths in pages from a thread.

## Do not

- Do not give `LocalStorage` a `client` property or a `clone` method. It has no client, and it is stateless between calls.
- Do not write the target file in place. A crash then leaves a partial object.
- Do not use `aiofiles`. `asyncio.to_thread` does the same thing without a dependency.
