# Activities

An activity is the code of a workflow that does I/O, for example a database write, an HTTP call, or a long computation. Temporal runs each activity at least one time. It retries a failed activity, and it can run an activity again after a worker crash. These rules make an activity correct under these conditions.

For a full example, see [example.md](./example.md). The examples omit imports.

## Write an activity

An activity is an entry point, as an endpoint is. It builds the service for one call and delegates. See the exemption for framework entry points in [../python/oop.md](../python/oop.md).

```python
class VideoActivities:
    """The activities of the video feature."""

    def __init__(self, database: Database, storage: FileStorage, encoder: Encoder) -> None:
        self._database = database
        self._storage = storage
        self._encoder = encoder

    @activity.defn
    async def transcode(self, params: RenditionInput) -> str:
        """Make one rendition. Return its storage key."""
        async with self._database.session() as session, heartbeat_every(timedelta(seconds=20)):
            service = RenditionService(
                RenditionRepository(session, self._storage), self._encoder, UnitOfWork(session)
            )
            return await service.make(params.video_id, params.resolution)
```

- The constructor gets only process-wide collaborators from the Container. See [setup.md](./setup.md#container).
- Open one database session for each call. The service owns the transaction through its `UnitOfWork`. See [../backend/sql.md](../backend/sql.md).
- An activity has no request. Put the tenant id or the owner id in its input, and build the scoped repository from it. A system job, for example a reconcile, reads all tenants. It uses a repository without the owner scope, and a comment gives the reason.
- The activity gives the service plain values. The service never imports `temporalio`.
- An activity that only calls Temporal, for example `notify_subscribers` or a reconcile step, uses the `Client` directly. It needs no service.

## Idempotency

Two runs of an activity with the same input must have the same effect as one run. Use the first technique that applies:

1. **Natural idempotency.** The write sets a final state, for example `UPDATE videos SET status = 'ready'`, an upsert on a business key, or a file under a key from the input.
2. **Operation key.** Give the write a unique key. For an external API, send the key as its idempotency key.

Rules for an operation key:

- A second write with the same key is a success, not an error. Use `INSERT ... ON CONFLICT DO NOTHING`, and return the stored result. A retry after a lost worker finds the key, and an error would fail the workflow.
- Make the key from business data, for example `f"receipt-{order_id}"`. Without a business key, use the workflow id, the activity type, and the input values that differ for each call, for example `f"{info.workflow_id}/{info.activity_type}/{params.resolution}"`.
- Never use `workflow_run_id` or `activity_id`. They change in a new run, so the effect repeats.
- A repeated call with the same values in one workflow needs a value that differs in the key. See [patterns.md](./patterns.md#a-second-job-for-the-same-key).
- Do not check "already done?" in one transaction and write in a second transaction. Two runs at the same time both pass the check.

### An effect without an idempotency key

An email or a webhook has no idempotency key. To send it at most a few times, do these steps in **one** transaction, as in [example.md](./example.md#4-the-activity-and-the-service):

1. Insert a record with the operation key and `ON CONFLICT DO NOTHING`. When the record exists, skip the send.
2. Send.
3. Commit.

- Never commit the record before the send. A crash after that commit loses the effect. A crash before the commit only sends again.
- With the default isolation level, `READ COMMITTED`, a second run waits on the unique key while the first transaction is open, and then skips.
- Give the send a client timeout that is shorter than `start_to_close_timeout`. The transaction stays open during the send.

## Errors and retries

- **The default retry policy has no limit.** Set a limit on each call: `RetryPolicy(maximum_attempts=...)` or `schedule_to_close_timeout`.
- `schedule_to_close_timeout` also counts the time that the call waits in the task queue.
- Only an [undo step](./patterns.md#undo-steps) has no attempt limit. A call to a [rate-limited](./patterns.md#rate-limits) provider sets its limit with `schedule_to_close_timeout`, not `maximum_attempts`.

This area adds one class variable, `RETRYABLE: ClassVar[bool] = False`, to the `AppError` of [../python/modular-design.md](../python/modular-design.md).

- Set `RETRYABLE = True` only on an error for a temporary failure, for example `MailerUnavailableError`.
- When the failure tells when to try again, for example a `429` response with a `Retry-After` header, raise a subclass of `RetryLaterError`:

```python
@dataclass(eq=False)
class RetryLaterError(AppError):
    TEMPLATE = "try again after {retry_after}"
    RETRYABLE = True
    retry_after: timedelta
```

| Error in the activity | Result |
|---|---|
| `AppError` with `RETRYABLE = False` | No retry. The workflow gets the error at once. The data or the request is wrong. |
| `AppError` with `RETRYABLE = True` | Retry with the policy. |
| `RetryLaterError(retry_after=...)` | Retry after `retry_after`. |
| Any other exception | Retry with the policy. It can be a bug. |

- The interceptor of [setup-code.md](./setup-code.md#interceptor) gives Temporal these decisions.
- The repository or the client converts each driver and network error into a feature error with `RETRYABLE = True`. See [../python/design-patterns/repository.md](../python/design-patterns/repository.md).
- After the last failure, the workflow gets the error. See [workflows.md](./workflows.md#failures).

## Timeouts and heartbeats

- Set `start_to_close_timeout` on each activity call. Without it, a lost worker blocks the workflow.
- An activity that can run longer than one minute sets `heartbeat_timeout` and sends heartbeats with `heartbeat_every` of [setup-code.md](./setup-code.md#heartbeats). Temporal then finds a lost worker within the heartbeat timeout. Temporal also delivers a cancel only through a heartbeat.
- Send a heartbeat at least one time in each third of `heartbeat_timeout`, for example each 20 s for a timeout of 1 min.
- To continue from a checkpoint after a retry, see [patterns.md](./patterns.md#checkpoints).

## CPU-bound work

- Run CPU-bound work, for example video encoding, in the process pool of the Container. Do not block the event loop. A blocked loop stops the heartbeats.
- Put CPU-bound activities on their own task queue and worker deployment. Set `max_concurrent_activities` to the number of cores.

## Logs

- The interceptor binds `workflow_id`, `activity_type`, and `attempt` to each log event. Do not log a whole input. Log the ids.

## Tests

- Call each activity method directly, without Temporal. Use a real database and autospec mocks for the other collaborators.
- Run each activity two times with the same input. Assert one effect.
- Make the first call raise a retryable error. Assert one effect after the retry. A test that waits for retry intervals uses `WorkflowEnvironment.start_local()`.
- Test that each feature error has the correct `RETRYABLE` value.

## Checklist

- [ ] Does the activity only build the service and call one method?
- [ ] Is the activity idempotent, and is a conflict on the operation key a success?
- [ ] Does each call set `start_to_close_timeout` and a retry limit, unless it is an undo?
- [ ] Does each temporary failure raise an `AppError` with `RETRYABLE = True`?
- [ ] Does an activity longer than one minute send heartbeats?
