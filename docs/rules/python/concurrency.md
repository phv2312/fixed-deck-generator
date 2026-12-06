# Concurrency

Run independent work at the same time, and set a limit for each dependency. The principle is in [design-principles.md](../common/design-principles.md). The basic async rules (`to_thread`, task references, `TaskGroup`, timeouts) are in [coding-style.md](./coding-style.md#async).

## Select the model

| Work | Use |
|---|---|
| I/O with an async library: HTTP, database, LLM, object storage | `async` and `await` in one event loop. |
| I/O with a blocking library only | `await asyncio.to_thread(...)` from async code, or a `ThreadPoolExecutor` from sync code. |
| CPU work in a C library that releases the GIL, for example Pillow, numpy, or lxml | `asyncio.to_thread(...)` or a `ThreadPoolExecutor`. |
| CPU work in pure Python that blocks the loop for a long time | A `ProcessPoolExecutor`. Measure first: the cost to pickle the data can be larger than the work. |
| Work that must survive a restart, or that takes longer than one request | A durable workflow engine, not a task in the process. |

- Do not mix models in one function. Only an entry point starts an event loop with `asyncio.run`. An async function does not block the loop.
- Do not call `asyncio.run` inside code that already runs in an event loop.

## Run independent calls in parallel

When two calls do not depend on each other, start them at the same time.

```python
class OrderService:
    async def load(self, order_id: UUID) -> OrderView:
        """Return an order with its customer and its items."""
        async with asyncio.TaskGroup() as group:
            order = group.create_task(self._orders.get(order_id))
            customer = group.create_task(self._customers.for_order(order_id))
            items = group.create_task(self._items.for_order(order_id))
        return OrderView(
            order=order.result(), customer=customer.result(), items=items.result()
        )
```

- Use `asyncio.TaskGroup` when all tasks must succeed. When one task fails, the group cancels the others.
- Use `asyncio.gather(..., return_exceptions=True)` only when a partial result is useful. Then check each result with `isinstance(result, BaseException)`, and log each failure. A cancelled task gives a `CancelledError`, which is not an `Exception`.
- Do not share a resource that is not safe for concurrent use between tasks, for example a database session or a file handle. Give each task its own resource.

## Errors from a task group

A `TaskGroup` raises an `ExceptionGroup`, not the error of the task. An error handler that expects a feature error then gets a different type, and the caller gets a generic server error.

When a feature error can come from a task, unwrap it at the group:

```python
class OrderService:
    async def load(self, order_id: UUID) -> OrderView:
        """Return an order. Raise the feature error of the first failed task."""
        try:
            async with asyncio.TaskGroup() as group:
                order = group.create_task(self._orders.get(order_id))
                items = group.create_task(self._items.for_order(order_id))
        except* AppError as errors:
            raise errors.exceptions[0] from None
        return OrderView(order=order.result(), items=items.result())
```

- Raise the first feature error. When a task runs its own task group, the first item can be a nested `ExceptionGroup`. Use `errors.exceptions[0]` only for a flat group, or unwrap to the first leaf error.
- When the group has more than one feature error, log the others before you raise.
- Errors that are not feature errors stay in the group. The error handler logs them as a defect.

## Limit concurrency

Each dependency has a limit: a rate limit, a connection pool, or a cost. Do not start an unbounded number of tasks.

- Put the limit in the client of the dependency, not in each caller. Then all callers share one limit.
- Use an `asyncio.Semaphore` for the limit. Read its size from the settings.
- Create the client with its semaphore one time, in the Container. See [dependency-injection.md](./dependency-injection.md).
- An `asyncio.Semaphore` binds to the event loop that first waits on it. Use one Container in one event loop. Build the Container inside the running loop, for example in the startup hook of the app, and build a new Container for each test loop.
- For a list of up to a few hundred items, create one task for each item. The client limits the calls. For a larger list, or a list of unknown size, use a fixed number of workers that read from an `asyncio.Queue` with a `maxsize`.

```python
class LlmClient:
    """Call the LLM provider. Run at most ``max_concurrency`` calls at the same time."""

    def __init__(self, http: httpx.AsyncClient, max_concurrency: int) -> None:
        self._http = http
        self._limit = asyncio.Semaphore(max_concurrency)

    async def complete(self, prompt: str) -> str:
        """Return the completion of ``prompt``."""
        async with self._limit:
            response = await self._http.post("/v1/complete", json={"prompt": prompt})
        response.raise_for_status()
        return response.json()["text"]
```

## Pools

- Give each executor a `max_workers` value from the settings. Do not use the default.
- Create each executor one time, in the Container. Register it on the `ExitStack`, so that the Container shuts it down.
- Make the size of a connection pool at least the size of the semaphore that uses it. Otherwise tasks wait for a connection, not for the limit.
- Give a `ProcessPoolExecutor` only top-level functions and data that can be pickled.

## Timeouts and cancellation

- Put one timeout around a group of parallel calls with `asyncio.timeout(...)`, in addition to the timeout of each call.
- Do not catch `asyncio.CancelledError` without a raise. Clean up in a `finally` block, then let the cancellation continue.

## Tests

- Test that a limit works: start more calls than the limit, and check the highest number of calls that ran at the same time.
- Test that a feature error from a task in a group reaches the caller as the feature error.
- Test the partial failure path of each `gather(..., return_exceptions=True)`.

## Checklist

- [ ] Do independent calls run in parallel?
- [ ] Does a feature error from a task group reach the caller unwrapped?
- [ ] Does each dependency have one concurrency limit in its client?
- [ ] Is each executor size and each limit a setting?
- [ ] Does each parallel task have its own session or handle?
- [ ] Does each `gather` with `return_exceptions=True` check and log each failure?
