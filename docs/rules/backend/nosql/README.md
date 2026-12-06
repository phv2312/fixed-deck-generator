# NoSQL Repositories (MongoDB, PyMongo Async)

This rule extends the Repository pattern in [repository.md](../../python/design-patterns/repository.md) for a MongoDB document store. It follows the structure of [sql.md](../sql.md). The examples use the PyMongo Async API and omit imports.

Use the PyMongo Async API (`AsyncMongoClient`). Motor is deprecated. Do not use an ODM. Use pydantic models and your own repository.

| File | Apply it when |
|---|---|
| This file | You write a document, a repository, or the shared database code. |
| [base-repository.md](./base-repository.md) | You write or change the base repository, or you need an example of a feature repository. |
| [modeling.md](./modeling.md) | You design documents, add an index, or change the shape of stored data. |
| [queries.md](./queries.md) | You write an update, a transaction, a list, pagination, or an aggregation. |
| [operations.md](./operations.md) | You set up the client, a database user, timeouts, or tests. |

## Classes of one entity

| Class | File | Use |
|---|---|---|
| `User` (pydantic) | `<feature>/models.py` | The document. It subclasses `BaseDocument`. |
| `UserDBUpdate` | `<feature>/models.py` | The values that `update` writes. It has only optional fields. The repository builds `$set` from the fields that are set. |
| `UserRepository` | `<feature>/repositories.py` | The indexes and the queries of one collection. |

A repository returns pydantic models. It never returns a `dict` or an `ObjectId`. There is no table class. A service never writes a Mongo operator. A repository method writes it.

## Shared code in `<app>/db/`

The code is in [base-repository.md](./base-repository.md).

- `MongoDatabase` owns the `AsyncMongoClient`. The Container creates one for each process and closes it at shutdown. See [dependency-injection.md](../../python/dependency-injection.md). Never create a client for each request.
- Create the client with `uuidRepresentation="standard"` and `tz_aware=True`. Without the first, the driver cannot encode a `UUID`. Without the second, a `datetime` has no time zone.
- The `AsyncCollection` is the store. There is no separate store class.
- Use a `UUID` for the id, and create it in the application. Do not use `ObjectId`.
- The method names are the same as in [sql.md](../sql.md): `get`, `find`, `find_many`, `create`, `update`, and `remove`. Each takes the keyword-only argument `session: Session | None = None`.
- Define `type Session = AsyncClientSession` in `<app>/db/`. A service imports `Session` from `<app>/db/`, not from `pymongo`.
- `restrain(query)` adds the scope conditions to a query. A scope mixin overrides it and calls `super().restrain(...)`.
- Join the conditions with `$and`. Then a scope never replaces a condition of the caller.
- Create each index with `named_index(name, keys, **options)`. Do not call `IndexModel` in a repository. `IndexModel` makes a name by itself, so a missing name is not visible.
- A soft delete needs the field `is_deleted` in each document. Old documents that lack it do not match `{"is_deleted": False}`. Add the field with a backfill migration.

## Rules

- A repository never uses `self._collection`. It uses `_find_one`, `_find_all`, `_modify`, `_modify_many`, and `_aggregate`. Each of them calls `restrain()`. A query that skips the scope is a security defect. A check finds each use of `_collection` outside `<app>/db/`. See [operations.md](./operations.md#checks).
- To write a custom atomic update, call `_modify` with the operators in a repository method, for example `$inc`. See `record_login` in [base-repository.md](./base-repository.md).
- `find_many` returns a `list`, and `count` returns the total. The service builds the `Page[T]` of [repository.md](../../python/design-patterns/repository.md).
- `translate_errors()` converts a failed connection and a timeout into `DatabaseUnavailableError`. Each base method that calls the driver uses it, also `create_indexes`. See [operations.md](./operations.md#resilience-and-observability).
- Convert other driver errors into feature errors. A `DuplicateKeyError` on a business key gives a feature error, for example `UserExistsError`. Catch `PyMongoError` and its subclasses only.
- Only `<app>/db/` and `repositories.py` import `pymongo`. See [operations.md](./operations.md#checks).
- With tenants, put `tenant_id` in each document, and add it in `restrain()`. Use one collection for all tenants. Take the tenant from a verified source, as in the first rule of [sql.md](../sql.md#multi-tenancy).

## Checklist

- [ ] Does each query go through a base helper, and does each filter come from typed parameters?
- [ ] Does the repository return models with a `UUID` id, and is each array bounded when you write?
- [ ] Does each write use update operators, and is it safe to repeat?
- [ ] Does only the `UnitOfWork` of a service start a transaction, with a reason in the pull request?
- [ ] Does each query have a named index that a migration creates?
- [ ] Does each document have a `schema_version`, with a test for an old shape?
- [ ] Does the service user lack the permissions to create or drop collections and indexes?
- [ ] Does the client have its timeouts from the settings, with no second layer of retry?
- [ ] Does each public method of a repository have a scope test, on a real MongoDB?
