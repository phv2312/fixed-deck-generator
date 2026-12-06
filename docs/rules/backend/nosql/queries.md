# Writes, transactions, and lists

The base code is in [base-repository.md](./base-repository.md).

## Writes and transactions

A write to one document is atomic. Use this as the main tool. When one operation must change two documents together, first check the data model.

- Change a document with update operators: `$set`, `$inc`, `$addToSet`, and `$pull`. Do not read a document, change it in memory, and replace it. Two writers lose one of the changes.
- When a read-modify-write is necessary, add a `version` field to the document. Call `update(id, changes, expected_version=old)`. When the version does not match, `update` raises `ConcurrentUpdateError`. When the document does not exist, it raises `DocumentNotFoundError`.
- Make each write safe to repeat. The driver or a workflow can send a write two times.
- A second `insert_one` with the same `_id` raises `DuplicateKeyError`. For a create that must be safe to repeat, use `create_once`. It uses `update_one` with `$setOnInsert` and `upsert=True`.
- An upsert on a business key needs a unique index on that key. Without it, two concurrent requests make two documents.
- A repository never starts a transaction. A transaction of many documents needs a replica set and costs more. Use it only when the data model cannot make the operation atomic. Write the reason in the pull request.
- A service owns the transaction through a `UnitOfWork`. It passes the `session` to each repository call. Do not share one `Session` between concurrent tasks.
- The `UnitOfWork` takes a callback. It is not a context manager like the one in [sql.md](../sql.md#sessions-and-transactions).
- The driver can run the callback again after a temporary error. Thus the callback must be safe to repeat. It has no side effect outside the transaction.
- Only `UnitOfWork.run` starts the transaction. The callback does not call `with_transaction`.
- `translate_errors()` lets a `TransientTransactionError` pass, so that the driver can retry. `UnitOfWork.run` converts the last error into `DatabaseUnavailableError`.

`UnitOfWork` is in `<app>/db/`, so it can import `pymongo`. A service imports only `Session`.

```python
class UnitOfWork:
    """Run a function in one transaction."""

    def __init__(self, client: AsyncMongoClient[Any]) -> None:
        self._client = client

    async def run[T](self, work: Callable[[Session], Awaitable[T]]) -> T:
        """Commit when ``work`` returns. Abort when it raises."""
        try:
            async with self._client.start_session() as session:
                return await session.with_transaction(work)
        except PyMongoError as error:
            if is_unavailable(error):
                raise DatabaseUnavailableError(str(error)) from error
            raise


class UserService:
    def __init__(
        self, users: UserRepository, memberships: MembershipRepository, uow: UnitOfWork
    ) -> None:
        self._users = users
        self._memberships = memberships
        self._uow = uow

    async def create(self, user: User, group_id: UUID) -> User:
        """Create the user and its membership of the group in one transaction."""

        async def work(session: Session) -> User:
            created = await self._users.create(user, session=session)
            membership = Membership(user_id=created.id, group_id=group_id)
            await self._memberships.create(membership, session=session)
            return created

        return await self._uow.run(work)
```

## Sort, filter, and pagination

- Define the sort keys of a feature as a `StrEnum`. Map each key to a field in the repository. Do not accept a raw field name from the user.
- Build each filter from typed parameters. Never give a `dict` from a payload to `find`.
- Add `_id` as the last sort key, so that the order is stable between pages.
- Limit the page size with a maximum, for example `Annotated[int, Field(ge=1, le=100)]`. Always give `limit` to a query that returns a list.
- Use keyset pagination when the collection can have more than 10,000 documents. `skip` reads and drops each skipped document. For a smaller collection `skip` is acceptable.
- A keyset filter for an ascending sort is `{"$or": [{key: {"$gt": last}}, {key: last, "_id": {"$gt": last_id}}]}`. For a descending sort, use `$lt`. The index is `(key, _id)`.
- The cursor is an opaque string. The repository encodes and validates it. A cursor that is not valid gives a feature error, not a 500.
- The list contract needs `total`. See [../../common/api-contract.md](../../common/api-contract.md). Get it with `count_documents` on the same restrained query. When it is too slow, change the contract. Do not return an estimate as an exact number.

## Other operations

- **Aggregation.** Use `_aggregate`. It adds a `$match` with the scope as the first stage. Put a `$match` and a `$limit` early in the pipeline. Avoid `$lookup`. When you must use it, add the scope of the other collection in the pipeline.
- **Other driver methods.** A repository does not call the driver. To use a projection, `distinct`, `insert_many`, or `bulk_write`, add a helper to `DocumentRepository`. See [base-repository.md](./base-repository.md#repository).
- **Many documents.** Use `_modify_many` for an update of many documents. Work in batches of 1,000 documents or less. Each batch must be safe to repeat.
- **Expiring data.** Use a TTL index (`expireAfterSeconds`) on a `datetime` field. MongoDB deletes the documents some time after they expire, not at the exact time. A query that must not return an expired document also filters on the date.
- **`distinct`.** Do not use it on a large collection. The result has the limit of 16 MB.
