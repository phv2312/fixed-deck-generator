# Base repository code

This file has the code of `<app>/db/`. The rules for it are in [README.md](./README.md). The examples omit imports.

## Documents

```python
class BaseDocument(BaseModel):
    """Base class of each document."""

    model_config = ConfigDict(populate_by_name=True)

    id: UUID = Field(default_factory=uuid4, alias="_id")
    schema_version: int = 1


class SoftDeleteDocument(BaseDocument):
    """Base class of a document that the repository hides instead of deleting."""

    is_deleted: bool = False
```

A document that uses `expected_version` has the field `version: int = 0`.

## Helpers

```python
type Session = AsyncClientSession


def named_index(name: str, keys: list[tuple[str, int]], **options: Any) -> IndexModel:
    """Return an index. The ``name`` is required."""
    return IndexModel(keys, name=name, **options)


def is_unavailable(error: PyMongoError) -> bool:
    """Return ``True`` when the error means that the database cannot answer."""
    return isinstance(error, AutoReconnect) or error.timeout


@asynccontextmanager
async def translate_errors() -> AsyncIterator[None]:
    """Raise ``DatabaseUnavailableError`` when the database cannot answer.

    An error with the label ``TransientTransactionError`` passes unchanged,
    so that ``with_transaction`` can run the callback again.
    """
    try:
        yield
    except PyMongoError as error:
        if error.has_error_label("TransientTransactionError") or not is_unavailable(error):
            raise
        raise DatabaseUnavailableError(str(error)) from error
```

## Repository

The base class gives the public methods and the protected helpers `_find_one`, `_find_all`, `_modify`, `_modify_many`, and `_aggregate`. A subclass uses only these helpers. It never uses `self._collection`. For any other driver method, for example `distinct`, a projection, or `insert_many`, add a helper here. The helper calls `restrain()` and `translate_errors()`.

```python
class DocumentRepository[ModelT: BaseDocument, IdT]:
    """Persist documents of one collection."""

    Model: type[ModelT]
    INDEXES: ClassVar[Sequence[IndexModel]] = ()

    def __init__(self, collection: AsyncCollection[dict[str, Any]]) -> None:
        self._collection = collection

    def restrain(self, query: dict[str, Any]) -> dict[str, Any]:
        """Return ``query`` with the scope conditions."""
        return query

    async def get(self, entity_id: IdT, *, session: Session | None = None) -> ModelT:
        """Return the document. Raise ``DocumentNotFoundError`` when it does not exist."""
        model = await self.find(entity_id, session=session)
        if model is None:
            raise DocumentNotFoundError(entity_id)
        return model

    async def find(self, entity_id: IdT, *, session: Session | None = None) -> ModelT | None:
        """Return the document, or ``None``."""
        return await self._find_one({"_id": entity_id}, session=session)

    async def find_many(
        self,
        query: dict[str, Any],
        *,
        sort: list[tuple[str, int]],
        limit: int,
        session: Session | None = None,
    ) -> list[ModelT]:
        """Return up to ``limit`` documents in ``sort`` order."""
        return await self._find_all(query, sort=sort, limit=limit, session=session)

    async def count(self, query: dict[str, Any], *, session: Session | None = None) -> int:
        """Return the number of documents that match ``query``."""
        async with translate_errors():
            return await self._collection.count_documents(self.restrain(query), session=session)

    async def create(self, model: ModelT, *, session: Session | None = None) -> ModelT:
        """Insert ``model``. Raise ``DocumentExistsError`` on a duplicate key."""
        async with translate_errors():
            try:
                await self._collection.insert_one(self._dump(model), session=session)
            except DuplicateKeyError as error:
                raise DocumentExistsError(model.id) from error
        return model

    async def create_once(self, model: ModelT, *, session: Session | None = None) -> bool:
        """Insert ``model`` when its id is new. Return ``False`` when the id exists.

        Raise ``DocumentExistsError`` on a duplicate business key. A new document has
        no scope, thus this method does not call ``restrain()``.
        """
        fields = {key: value for key, value in self._dump(model).items() if key != "_id"}
        async with translate_errors():
            try:
                result = await self._collection.update_one(
                    {"_id": model.id}, {"$setOnInsert": fields}, upsert=True, session=session
                )
            except DuplicateKeyError as error:
                if "_id" in (error.details or {}).get("keyPattern", {}):
                    return False
                raise DocumentExistsError(model.id) from error
        return result.upserted_id is not None

    async def update(
        self,
        entity_id: IdT,
        changes: BaseModel,
        *,
        expected_version: int | None = None,
        session: Session | None = None,
    ) -> ModelT:
        """Write the set fields of ``changes``. Return the new document.

        With ``expected_version``, the write succeeds only when the document has this
        ``version``, and it adds 1 to it. Else it raises ``ConcurrentUpdateError``.
        The fields ``id`` and ``version`` of ``changes`` are ignored.
        """
        operators: dict[str, Any] = {}
        if fields := changes.model_dump(
            exclude_unset=True, exclude={"id", "version"}, by_alias=True
        ):
            operators["$set"] = fields
        where = None
        if expected_version is not None:
            operators["$inc"] = {"version": 1}
            where = {"version": expected_version}
        if not operators:
            return await self.get(entity_id, session=session)
        return await self._modify(entity_id, operators, where=where, session=session)

    async def remove(self, entity_id: IdT, *, session: Session | None = None) -> None:
        """Delete the document. Do nothing when it does not exist."""
        async with translate_errors():
            await self._collection.delete_one(self.restrain({"_id": entity_id}), session=session)

    async def create_indexes(self) -> None:
        """Create the indexes of ``INDEXES``. The migration command calls this method."""
        if self.INDEXES:
            async with translate_errors():
                await self._collection.create_indexes(list(self.INDEXES))

    async def _find_one(
        self, query: dict[str, Any], *, session: Session | None = None
    ) -> ModelT | None:
        async with translate_errors():
            document = await self._collection.find_one(self.restrain(query), session=session)
        return None if document is None else self.Model.model_validate(document)

    async def _find_all(
        self,
        query: dict[str, Any],
        *,
        sort: list[tuple[str, int]],
        limit: int,
        session: Session | None = None,
    ) -> list[ModelT]:
        async with translate_errors():
            cursor = self._collection.find(
                self.restrain(query), sort=sort, limit=limit, session=session
            )
            return [self.Model.model_validate(document) async for document in cursor]

    async def _modify(
        self,
        entity_id: IdT,
        operators: dict[str, Any],
        *,
        where: dict[str, Any] | None = None,
        session: Session | None = None,
    ) -> ModelT:
        """Apply update operators to one document and return it."""
        async with translate_errors():
            document = await self._collection.find_one_and_update(
                self.restrain({"_id": entity_id, **(where or {})}),
                operators,
                return_document=ReturnDocument.AFTER,
                session=session,
            )
        if document is not None:
            return self.Model.model_validate(document)
        if where is not None and await self.find(entity_id, session=session) is not None:
            raise ConcurrentUpdateError(entity_id)
        raise DocumentNotFoundError(entity_id)

    async def _modify_many(
        self, query: dict[str, Any], operators: dict[str, Any], *, session: Session | None = None
    ) -> int:
        """Apply update operators to each document that matches ``query``. Return the count."""
        async with translate_errors():
            result = await self._collection.update_many(
                self.restrain(query), operators, session=session
            )
        return result.modified_count

    async def _aggregate(
        self, pipeline: list[dict[str, Any]], *, session: Session | None = None
    ) -> list[dict[str, Any]]:
        """Run ``pipeline`` after a ``$match`` stage with the scope."""
        stages = [{"$match": self.restrain({})}, *pipeline]
        async with translate_errors():
            cursor = await self._collection.aggregate(stages, session=session)
            return await cursor.to_list()

    def _dump(self, model: ModelT) -> dict[str, Any]:
        return model.model_dump(by_alias=True)
```

## Scope mixin and a feature repository

```python
class SoftDeleteMixin[ModelT: SoftDeleteDocument, IdT](DocumentRepository[ModelT, IdT]):
    """Hide the documents that have ``is_deleted``."""

    def restrain(self, query: dict[str, Any]) -> dict[str, Any]:
        live = {"is_deleted": False}
        return super().restrain({"$and": [query, live]} if query else live)

    async def remove(self, entity_id: IdT, *, session: Session | None = None) -> None:
        """Mark the document as deleted. Do nothing when it does not exist."""
        with suppress(DocumentNotFoundError):
            await self._modify(entity_id, {"$set": {"is_deleted": True}}, session=session)


class UserRepository(SoftDeleteMixin[User, UUID]):
    """Persist users."""

    Model = User
    INDEXES = (
        named_index(
            "username_unique",
            [("username", ASCENDING)],
            unique=True,
            partialFilterExpression={"is_deleted": False},
        ),
    )

    async def find_by_username(
        self, username: str, *, session: Session | None = None
    ) -> User | None:
        """Return the user with ``username``, or ``None``."""
        return await self._find_one({"username": username}, session=session)

    async def record_login(self, user_id: UUID, *, session: Session | None = None) -> User:
        """Add 1 to the login count of the user."""
        return await self._modify(user_id, {"$inc": {"login_count": 1}}, session=session)
```

## Errors

`DocumentNotFoundError`, `DocumentExistsError`, `ConcurrentUpdateError`, and `DatabaseUnavailableError` are `AppError` classes in `<app>/db/exceptions.py`. `DatabaseUnavailableError` has the status 503. See [modular-design.md](../../python/modular-design.md). A feature repository can catch them and raise its own error, for example `UserNotFoundError`.
