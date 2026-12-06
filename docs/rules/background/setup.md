# Setup

Do this setup one time in each repo. Read this file. Copy the code of [setup-code.md](./setup-code.md) without reading it.

The examples omit imports.

## Steps

| Step | Part | Action | When |
|---|---|---|---|
| 1 | [Container](#container) and `TemporalDep` | Add the client and the activity classes. | First day |
| 2 | [Interceptor](./setup-code.md#interceptor) and [runner](./setup-code.md#runner) | Copy. | First day |
| 3 | `RETRYABLE` and `RetryLaterError` of [activities.md](./activities.md#errors-and-retries) | Add to the `AppError` of the repo. | First day |
| 4 | [Worker process](#worker-process) | Change the task queues, the workflows, and the activities. | First day |
| 5 | [Import contracts](./setup-code.md#import-contracts) | Replace `app` with the name of the package. | First day |
| 6 | [Heartbeats](./setup-code.md#heartbeats) | Copy. | The first activity longer than one minute |
| 7 | [Schedules](./setup-code.md#schedules) | Change `APP_NAME` and the list of schedules. | The first schedule |

For a local server, run `temporal server start-dev`.

This area uses these names from other areas:

| Name | Owner |
|---|---|
| `AppError` | [../python/modular-design.md](../python/modular-design.md) |
| `Container`, `ContainerDep` | [../python/dependency-injection.md](../python/dependency-injection.md), [../backend/fastapi.md](../backend/fastapi.md) |
| `Database`, `UnitOfWork` | [../backend/sql.md](../backend/sql.md) |
| `bound_contextvars` | [../python/logging.md](../python/logging.md) |
| The exemption of entry points | [../python/oop.md](../python/oop.md) |

## Layout

```
<app>/
  temporal_main.py   # the main of the worker process
  temporal/          # the code of setup-code.md
  <feature>/
    flows.py         # the task queue name and the input models
    workflows.py     # deterministic code only
    activities.py
    starts.py        # optional: one start, by type name, for two entry points
```

Services, repositories, models, and `flows.py` never import `temporalio`. The import contracts enforce it. Code review checks that a workflow does I/O only through `workflow.execute_activity*`.

## Container

The Container of [../python/dependency-injection.md](../python/dependency-injection.md) creates these objects:

- The `Client`. Connect it in `__aenter__`, with `data_converter=pydantic_data_converter`.
- **Each process uses the same converter.** A different converter cannot read the histories.
- Each activity class, one time, as a `@cached_property`. A worker gets its bound methods.
- Only for CPU-bound work: one `ProcessPoolExecutor`, as a `@cached_property`. Register its `shutdown` on the exit stack.

Give the address, the namespace, and the API key in the settings. Type the API key as `SecretStr`. An endpoint gets the client from a request dependency:

```python
async def get_temporal(container: ContainerDep) -> Client:
    """Return the Temporal client of the process."""
    return container.temporal


TemporalDep = Annotated[Client, Depends(get_temporal)]
```

## Worker process

The main follows the entry point steps of [../python/modular-design.md](../python/modular-design.md):

```python
async def main() -> None:
    """Run the workers of each task queue until SIGTERM."""
    settings = Settings()
    configure_logging(settings)
    async with Container(settings) as container:
        workers = [
            Worker(
                container.temporal,
                task_queue=ORDERS_QUEUE,
                workflows=[SendReceipt],
                activities=[container.order_activities.send_receipt],
                interceptors=[AppErrorInterceptor()],
                max_concurrent_activities=settings.max_concurrent_activities,
                graceful_shutdown_timeout=timedelta(seconds=30),
            ),
        ]
        await run_until_sigterm(workers)
```

- Give each feature one task queue. Its name is a constant in `<feature>/flows.py`.
- Add a separate task queue for CPU-bound work, for a [rate-limited](./patterns.md#rate-limits) provider, or for a slow job. The workflow sets `task_queue` on each activity call that goes to it.
- Scale with more processes on the same task queue. Use a separate deployment for a task queue that needs other machines.
- Size the database pool for `max_concurrent_activities`. Each running activity can hold one session.
- On `SIGTERM`, an activity has `graceful_shutdown_timeout` to finish. Then Temporal retries it on another worker. **Make the grace time of the deployment longer than this timeout.**

## Production

- Alert on failed workflows. A failed workflow is a job that failed after all retries. After a fix, start it again with the same id.
- Alert on the workflow task failure metric of the SDK. A bug in workflow code does not fail the workflow. Temporal retries the workflow task, and the run stops until a fix or a rollback.
- **Do not set `workflow_failure_exception_types=[Exception]` on the worker.** A non-determinism error after a bad deploy then fails each running workflow, and a rollback cannot save them.

## Tests

- Test the Container wiring one time: build it with test settings, and check that each worker gets its workflows and activities.

## Checklist

- [ ] Does the Container connect one client with the pydantic converter?
- [ ] Does each worker get the `AppErrorInterceptor`?
- [ ] Is the database pool large enough for the concurrent activities?
- [ ] Do the two import contracts pass, and do the two alerts exist?
