# Setup Code

Copy this code one time into each repo. You do not need to read it. The rules that it follows are in [setup.md](./setup.md).

The examples omit imports.

## Interceptor

`<app>/temporal/interceptors.py`. It converts each `AppError` of an activity into an `ApplicationError` with the retry decision of [activities.md](./activities.md#errors-and-retries). It also binds the log context.

```python
class AppErrorInterceptor(Interceptor):
    """Convert app errors of activities into Temporal errors."""

    def intercept_activity(self, inbound: ActivityInboundInterceptor) -> ActivityInboundInterceptor:
        return _AppErrorInbound(inbound)


class _AppErrorInbound(ActivityInboundInterceptor):
    async def execute_activity(self, params: ExecuteActivityInput) -> Any:
        info = activity.info()
        try:
            with bound_contextvars(
                workflow_id=info.workflow_id, activity_type=info.activity_type, attempt=info.attempt
            ):
                return await super().execute_activity(params)
        except AppError as error:
            raise ApplicationError(
                str(error),
                type=type(error).__name__,
                non_retryable=not error.RETRYABLE,
                next_retry_delay=error.retry_after if isinstance(error, RetryLaterError) else None,
            ) from error
```

`Interceptor` is `temporalio.worker.Interceptor`. Give it to each `Worker`. Do not give it to `Client.connect`.

## Heartbeats

`<app>/temporal/heartbeat.py`. For the checkpoint argument, see [patterns.md](./patterns.md#checkpoints).

```python
@asynccontextmanager
async def heartbeat_every(
    interval: timedelta, checkpoint: Callable[[], object] | None = None
) -> AsyncIterator[None]:
    """Send activity heartbeats, with the current checkpoint, while the block runs."""

    async def beat() -> None:
        while True:
            try:
                activity.heartbeat(*([checkpoint()] if checkpoint else []))
            except Exception:
                logger.exception("heartbeat_failed")
            await asyncio.sleep(interval.total_seconds())

    task = asyncio.create_task(beat())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
```

## Runner

`<app>/temporal/runner.py`. It stops all workers at the same time. Thus the total stop time is one `graceful_shutdown_timeout`.

```python
async def run_until_sigterm(workers: Sequence[Worker]) -> None:
    """Run the workers until SIGTERM, SIGINT, or a fatal worker error. Then stop all at once."""
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(signum, stop.set)
    runs = [asyncio.create_task(worker.run()) for worker in workers]
    stopped = asyncio.create_task(stop.wait())
    await asyncio.wait([stopped, *runs], return_when=asyncio.FIRST_COMPLETED)
    stopped.cancel()
    await asyncio.gather(*(worker.shutdown() for worker in workers))
    await asyncio.gather(*runs)
```

## Schedules

`<app>/temporal/schedules.py`. A deploy command calls `ensure_schedules`. The rules are in [starting.md](./starting.md#later-and-on-a-schedule).

```python
SCHEDULES = {
    f"{APP_NAME}-welcome-reconcile": Schedule(
        action=ScheduleActionStartWorkflow(
            "ReconcileWelcome", id=f"{APP_NAME}-welcome-reconcile", task_queue=USERS_QUEUE
        ),
        spec=ScheduleSpec(intervals=[ScheduleIntervalSpec(every=timedelta(minutes=5))]),
        policy=SchedulePolicy(overlap=ScheduleOverlapPolicy.SKIP),
    ),
}


async def ensure_schedules(client: Client) -> None:
    """Create or update each schedule of the app. Delete each schedule of the app not in the code."""
    for schedule_id, schedule in SCHEDULES.items():
        try:
            await client.create_schedule(schedule_id, schedule)
        except ScheduleAlreadyRunningError:
            handle = client.get_schedule_handle(schedule_id)
            await handle.update(lambda _, schedule=schedule: ScheduleUpdate(schedule=schedule))
    async for entry in await client.list_schedules():
        if entry.id.startswith(f"{APP_NAME}-") and entry.id not in SCHEDULES:
            await client.get_schedule_handle(entry.id).delete()
```

## Import contracts

Add these contracts to the import-linter configuration. Replace `app` with the name of the package.

```ini
[importlinter]
root_packages =
    app
include_external_packages = True

[importlinter:contract:no-temporal-in-core]
name = Core code does not import Temporal
type = forbidden
source_modules =
    app.*.services
    app.*.repositories
    app.*.models
    app.*.flows
forbidden_modules =
    temporalio

[importlinter:contract:deterministic-workflows]
name = Workflows do no I/O
type = forbidden
source_modules =
    app.*.workflows
forbidden_modules =
    app.*.services
    app.*.repositories
    sqlalchemy
    httpx
allow_indirect_imports = True
```

- `include_external_packages = True` is necessary to forbid a third-party package.
- `allow_indirect_imports = True` is necessary, because a workflow imports `activities.py`. Thus the second contract checks only direct imports.
