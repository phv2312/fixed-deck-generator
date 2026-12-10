# Repository

Use a repository to keep storage I/O out of the services.

The examples omit imports.

## Use it when

Code reads or writes persistent data: files, a database, a cache, or a remote API that stores records.

## Structure

Use two layers.

1. **Store.** It does the raw I/O for one location: one directory, one table, or one bucket. It knows paths, SQL, or HTTP. It does not know the domain rules. For file storage, use a `FileStorage` backend. See [storages/](./storages/README.md).
2. **Repository.** It gives a domain API: `get`, `find`, `save`, `delete`. It takes the store in its constructor.

```python
class OrderRepository:
    """Persist orders."""

    def __init__(self, store: JsonDirStore) -> None:
        self._store = store

    def get(self, order_id: str) -> Order:
        """Return the order. Raise ``OrderNotFoundError`` when it does not exist."""
        order = self.find(order_id)
        if order is None:
            raise OrderNotFoundError(order_id)
        return order

    def find(self, order_id: str) -> Order | None:
        """Return the order, or ``None`` when it does not exist."""
        return self._store.read(order_id, Order)

    def save(self, order: Order) -> None:
        """Write ``order``."""
        self._store.write(order.id, order)
```

For a relational database, the database session is the store. A repository can then return ORM objects.

## Rules

- A repository returns domain models. It never returns a `dict`, a path, or a raw response.
- `get` returns an item that must exist and raises a typed "not found" error. `find` returns `None` when the item is absent.
- A repository of a single document that every project has, for example its plan, can return an empty default from `get` when the file does not exist. Then the caller has one way to read, and no `None` branch.
- A repository owns the operations on its own data. Put a change of one document, such as adding a slide or counting a revision, in its repository and not in a service.
- A repository can have a verb of its domain, for example `commit` or `add_slide`, in addition to `get`, `find`, `save`, and `delete`. The verb still returns a domain model.
- A repository does not call another repository, and a bundle of repositories does not join them. A value that needs two repositories is computed by the caller, a service or an API layer, with a method of a model. For example the caller reads the plan and the stored phase, then calls `Plan.phase(stored)`.
- Return a `Page[T]` with `items` and `total` for a paged list. Do not return a tuple.
- Convert storage and driver errors into feature errors.
- Make a write atomic when a partial write can corrupt data.
- A service never opens a file, builds SQL, or calls a store directly.
- Use a generic repository when many models need only `get`, `save`, and `delete`.
- When you need two backends of one store, make them strategies. See [strategy.md](./strategy.md). Services depend on the base class.

## External clients

A client that does not store records is not a repository, for example an LLM API or an email sender.

- Create it in the Container. Give it to the service through the constructor.
- Wrap the third-party SDK in a small class of your own.
- Define a `Protocol` when you need a second backend or a fake.

Test a file repository against a real store in `tmp_path`.

## Checklist

- [ ] Does each service get its data only through repositories?
- [ ] Does each repository raise feature errors, and use `get` and `find` correctly?
