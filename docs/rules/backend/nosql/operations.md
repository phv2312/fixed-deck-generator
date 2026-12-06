# Security, resilience, and tests

The base code is in [base-repository.md](./base-repository.md).

## Security

The general rules are in [security.md](../security.md). Add these:

- **Operator injection.** An operator such as `$ne`, `$regex`, or `$where` in user input changes a query. Validate each input with a type before it reaches a query, for example `username: str`. Never build a query from a `dict` that a user sent. Use `re.escape` for a user value in `$regex`.
- Never use `$where` or `$function`.
- Use TLS and authentication on each connection. Keep the connection string in a `SecretStr`.
- Do not give the service the role `readWrite`. It includes `dropCollection`, `createCollection`, `createIndex`, and `dropIndex`. Give the service a custom role with `find`, `insert`, `update`, and `remove` on its own database.
- Give the migration command a different user. It needs `createCollection`, `createIndex`, and `dropIndex`. The service must not have these permissions.
- Create each collection and its indexes in a migration. Then the service never needs to create a collection.

## Resilience and observability

The general rules are in [resilience.md](../resilience.md) and [observability.md](../observability.md). Add these:

- Set `connectTimeoutMS`, `serverSelectionTimeoutMS`, and `timeoutMS` from the settings.
- `timeoutMS` limits each operation. Make it shorter than the timeout of the caller. Do not set `socketTimeoutMS` or `maxTimeMS` with it.
- `with_transaction` retries a temporary error for up to 120 seconds. Set `timeoutMS` so that a transaction stops sooner.
- The driver retries a read or a write after a temporary error. The number of retries depends on the driver version and on `timeoutMS`. Keep `retryReads` and `retryWrites` on. Do not add `tenacity` around a repository call. See [resilience.md](../resilience.md#one-layer).
- Convert a connection failure and a timeout into `DatabaseUnavailableError`, which returns 503. `translate_errors()` does it in the repository, so that `app.api` never imports `pymongo`.
- Run `ping` at startup, so that a wrong connection setting fails at once. Do not call the database in `/health/ready`. See [resilience.md](../resilience.md#health-checks).
- Set `w="majority"` for data that must not be lost. Do not read from a secondary for data that a user just wrote.
- Add a `CommandListener` that logs a slow command at `warning` level, with the command name, the collection, and the duration. It must not block, and it must not do I/O. Never log the query or the values.

## Tests

- Test a repository against a real MongoDB of the production version. Start it with `testcontainers`. Do not use `mongomock`. It does not support all operators, and it hides a missing index.
- Start the container one time for each test session, as a single-node replica set when the code uses transactions. Run the migration command one time.
- With `pytest-xdist`, give each worker its own database. Delete the documents after each test.
- Test each unique index with a duplicate.
- Test the scope of each public method of each repository. A document of another tenant or owner, and a deleted document, are not returned and not changed.
- Add a test that lists the public methods, so that a new method needs a scope test.
- Test `translate_errors()`: a `NetworkTimeout` gives `DatabaseUnavailableError`, and an error with the label `TransientTransactionError` passes unchanged.
- Test the `UnitOfWork`: when the callback raises, no document is written.
- Run one test with the service role on a container that has authentication. Creating a collection must fail.
- Test each filter with an operator as input, for example `{"$ne": ""}`. The input must fail validation before the query.
- A session-scoped async client needs session-scoped event loops. See [sql.md](../sql.md#tests).

```python
async def test_get_is_scoped(users: UserRepository, deleted_user: User) -> None:
    """Test that ``get`` does not return a deleted user."""
    with pytest.raises(DocumentNotFoundError):
        await users.get(deleted_user.id)


# Write one ``test_<method>_is_scoped`` for each public method, in the same way.


def test_each_public_method_has_a_scope_test() -> None:
    """Test that each public method of the repository has a ``test_<method>_is_scoped``."""
    methods = inspect.getmembers(UserRepository, inspect.iscoroutinefunction)
    public = {name for name, _ in methods if not name.startswith("_")}
    public -= {"create", "create_once", "create_indexes"}
    tests = {name for name in globals() if name.endswith("_is_scoped")}
    assert tests == {f"test_{name}_is_scoped" for name in public}
```

## Checks

Add an import-linter contract, and set `include_external_packages = True`. See [layers.md](../layers.md). The contract must allow the chain `services → repositories → pymongo`, thus it sets `allow_indirect_imports`. `models.py` can import `bson` types, for example `Decimal128`, but not `pymongo`.

Remove from `source_modules` each module that your project does not have. import-linter fails on a module that does not exist.

```ini
[importlinter:contract:mongo-only-in-db]
name = Only the repositories import the Mongo driver
type = forbidden
source_modules =
    app.api
    app.main
    app.*.services
    app.*.router
    app.*.deps
    app.*.payloads
    app.*.models
    app.*.exceptions
forbidden_modules =
    pymongo
allow_indirect_imports = True
```

Add these checks. Each command must print nothing:

```bash
# Server-side JavaScript
grep -rnE '\$(where|function|accumulator)|map_reduce' app/
# Run from the project root. Change "app" to the name of your package.
# A raw collection outside app/db/ skips restrain(). A direct IndexModel has no required name.
grep -rnw '_collection' app --include='*.py' | grep -v '^app/db/'
grep -rn 'IndexModel(' app --include='*.py' | grep -v '^app/db/'
```

Run `grep -rnw readWrite infra/` on the code that creates the database users. Change `infra/` to the folder of your project. It must print nothing.
