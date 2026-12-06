# Patterns

Each section solves one problem that some jobs have. Read a section only when its "Use it when" line is true for your job. A job of one step, such as [example.md](./example.md), needs none of them.

The examples omit imports.

| Pattern | Use it when |
|---|---|
| [Reconcile](#reconcile) | A request writes a row and then starts a workflow, or a job keeps a status column. |
| [Other features](#other-features) | A fact in one feature must start work in other features. |
| [Undo steps](#undo-steps) | A later step fails, and the effects of the earlier steps must be removed. |
| [Cancel](#cancel) | A user or a system can stop a running job. |
| [A second job for the same key](#a-second-job-for-the-same-key) | A second job for one key is legitimate, for example a new version of a file. |
| [Signals, updates, and queries](#signals-updates-and-queries) | A caller sends input to a running workflow, or reads its state. |
| [Order for each key](#order-for-each-key) | The changes to one entity must apply in a fixed order. |
| [Long loops](#long-loops) | A workflow loops for a long time, or handles many small items. |
| [Large fan-out](#large-fan-out) | One job starts work for thousands of targets. |
| [Rate limits](#rate-limits) | An activity calls a provider with a rate limit. |
| [Checkpoints](#checkpoints) | A long activity must continue from its last point after a retry. |
| [Priority and fairness](#priority-and-fairness) | Some jobs must run before others, or one tenant must not block the others. |

## Reconcile

Use it when a request writes a row and then starts a workflow, or when a job keeps a status column. A crash between the commit and the start leaves a row with no workflow. A run can also close without a final status, for example after a terminate, an execution timeout, or a failed status write.

A reconcile workflow runs on a schedule, for example every 5 minutes, with `ScheduleOverlapPolicy.SKIP`. These rules apply to each reconcile:

- **Read only a window of rows**, for example from 5 minutes to 3 days old. A newer row can still get its start from the endpoint.
- **Keep the end of the window shorter than the retention period.** Otherwise `describe` does not find an old failed run, and the reconcile starts it again. See [starting.md](./starting.md#ids-and-policies).
- **Read all pages, with a cursor.** A fixed limit without a cursor returns the same skipped rows each time, and a newer row is never read.
- An activity calls `describe` on the workflow handle. An `RPCError` with the status `RPCStatusCode.NOT_FOUND` means that no run exists.
- One failed start does not stop the other starts. The run fails at the end, so the alert fires.
- Start the endpoint and the reconcile from one start function in `<feature>/starts.py`. Then they use the same id and policies.

### Without a status column

For example, a user and the record of its welcome email. The code is in [example-signup.md](./example-signup.md#3-the-reconcile).

1. Read the rows in the window that have no effect record.
2. Start the workflow only when no run exists. A failed run stays failed until a person starts it again.
3. At the first deploy, the existing rows have no record. Insert their records first. Otherwise each row of the window gets the effect.
4. The record must be in the database of the app. When the only effect is an external call with an idempotency key, write a record in the same activity after the call.

### With a status column

The statuses are `pending`, then `running`, then a final status. Each status write sets a `status_changed_at` column.

1. The first activity sets `running`. It also accepts a `failed` row (a start after a fix) and a `running` row (a retry). The last activity sets the final status.
2. The reconcile reads the `pending` and `running` rows with a `status_changed_at` in the window.
3. No run and a `pending` row: start the workflow.
4. No run and a `running` row: set the row to `failed`. The run is gone, for example after the retention period.
5. A closed run: set the row to `cancelled` when the run was cancelled. Otherwise set it to `failed`.
6. Write each status with a conditional update: `WHERE id = :id AND status = :read_status AND status_changed_at = :read_time`. Then the reconcile does not replace a status that a new run wrote after the read.
7. Never start a workflow for a `failed` row. Otherwise a workflow with a bug starts again every 5 minutes. A person starts it again after a fix.

Test that the reconcile starts a workflow only for a row in the window with no run, does not restart a failed run, and reads a second page.

## Other features

Use it when a fact in one feature must start work in other features, for example `video uploaded` starts thumbnails and search indexing. Temporal has no publish and subscribe.

- The owner workflow calls one activity, `notify_subscribers`. It calls `client.start_workflow` for each subscriber, with the [id policies](./starting.md#ids-and-policies).
- Do not use child workflows for this. A child start has no `id_conflict_policy`.
- Start each subscriber workflow by its type name. Use the task queue constant and the input model from the `flows.py` of the subscriber. A feature never imports the `workflows.py` or the `activities.py` of another feature.
- Make each subscriber workflow id from the subscriber and the fact, for example `f"search-index-video-{video_id}"`. A retry of the activity then starts no second run.
- Keep the subscribers of one fact in one tuple in the owner module. When many teams subscribe to one fact, use an event log instead.

## Undo steps

Use it when a later step fails, and the effects of the earlier steps must be removed.

Keep a list of undo activities in the workflow. On a failure, run them in reverse order, then raise the error again.

```python
FORWARD = {
    "start_to_close_timeout": timedelta(minutes=1),
    "retry_policy": RetryPolicy(maximum_attempts=5),
    "cancellation_type": ActivityCancellationType.WAIT_CANCELLATION_COMPLETED,
}
UNDO = {
    "start_to_close_timeout": timedelta(minutes=1),
    "schedule_to_close_timeout": timedelta(days=1),
}


type Step = Callable[[FileActivities, BaseModel], Awaitable[None]]


@workflow.defn
class UploadFile:
    @workflow.run
    async def run(self, params: UploadInput) -> None:
        undo: list[Callable[[], Awaitable[None]]] = []
        try:
            undo.append(lambda: self._undo(FileActivities.release_quota, params))
            await self._forward(FileActivities.reserve_quota, params)
            undo.append(lambda: self._undo(FileActivities.delete_blob, params))
            await self._forward(FileActivities.store_blob, params)
        except BaseException:
            undo_failed = False
            for step in reversed(undo):
                try:
                    await step()
                except Exception:
                    workflow.logger.exception("An undo step failed.")
                    undo_failed = True
            if undo_failed:
                raise ApplicationError("An undo step failed.", non_retryable=True)
            raise

    async def _forward(self, step: Step, params: BaseModel) -> None:
        """Run one forward step. Raise when a cancel came while the step ran."""
        await workflow.execute_activity_method(step, params, **FORWARD)
        if workflow.cancellation_reason() is not None:
            raise asyncio.CancelledError

    async def _undo(self, step: Step, params: BaseModel) -> None:
        await workflow.execute_activity_method(step, params, **UNDO)
```

`_forward` also does step 3 of [Cancel](#cancel). Use it only for forward steps.

- Add the undo of a step to the list **before** the step runs. The last attempt of a step can commit and then time out. Thus each undo accepts a step that did not run.
- Each undo activity is idempotent.
- An undo must not stop before it succeeds. Give each undo call no attempt limit and a long `schedule_to_close_timeout`, for example one day.
- Run each undo in its own `try` that catches `Exception`, never `BaseException`.
- After all undo steps, raise the error of the forward step. When an undo failed, raise an `ApplicationError` instead, also after a cancel. A person then finishes the undo.
- The undo steps finish in the run that failed. A new start after a fix runs only the forward steps.
- An undo also frees the operation key of its step. Otherwise a new run skips the step.
  - For a database effect, delete the key record in the same transaction as the undo.
  - An external API keeps its idempotency key. Thus start again with a new revision. See [A second job for the same key](#a-second-job-for-the-same-key).
- No forward step may still run when the undo steps start:
  - Give each forward step that has an undo `cancellation_type=ActivityCancellationType.WAIT_CANCELLATION_COMPLETED`.
  - Run parallel steps with `run_parallel` below. On a failure, it cancels the other steps in a fixed order and waits for each one. A plain `asyncio.gather` does not cancel them.
  - A step without heartbeats does not get the cancel. It runs to its end, and `run_parallel` waits for it.

```python
async def run_parallel(steps: Sequence[Awaitable[None]]) -> None:
    """Run the steps at the same time. On a failure, stop each step, then raise the error."""
    tasks = [asyncio.ensure_future(step) for step in steps]
    try:
        await asyncio.gather(*tasks)
    except BaseException:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise
```

Add the undo of each parallel step to the list before `run_parallel` starts. In a loop, bind the item with `partial`. A `lambda` sees only the last item:

```python
for part in params.parts:
    undo.append(partial(self._undo, FileActivities.delete_part, PartInput(part=part)))
await run_parallel(
    [self._forward(FileActivities.store_part, PartInput(part=part)) for part in params.parts]
)
```

## Cancel

Use it when a user or a system can stop a running job, for example a user deletes a video during its transcode.

1. Call `cancel()` on the workflow handle.
2. The workflow catches `asyncio.CancelledError`, runs the undo steps, and writes the status `cancelled` in an activity. Then it raises the error again. When an undo failed, it writes `failed` instead.
3. A step with `WAIT_CANCELLATION_COMPLETED` can end normally after the cancel request, and then the SDK does not raise `asyncio.CancelledError`. Thus check `workflow.cancellation_reason()` after each such step, as `_forward` does.

A terminated run and a run that reaches its execution timeout run no more code. The [reconcile](#reconcile) workflow finds their rows.

## A second job for the same key

Use it when a second job for one key is legitimate, for example a new index of a changed file. Without it, the id policies drop the second job.

- Put a revision in the workflow id, for example `f"document-index-{file_id}-{revision}"`. Put it in the operation keys too.
- The revision changes when the input changes, for example a hash of the file content.
- After an undo of an external effect, the content is the same, but the revision must change. Use a counter on the row, and increase it for each new attempt.
- A repeated activity call in one workflow, for example in a weekly loop, needs a value that differs in the input and in the key, for example `week=2026-49` or a change id from the caller.

## Signals, updates, and queries

Use it when a caller sends input to a running workflow, or reads its state.

| Use | When |
|---|---|
| Update | A caller sends input and needs a result or a validation, for example "approve this document". |
| Signal | A caller sends input and needs no result. |
| Query | A caller reads the live state of the workflow while the workers run, for example its progress. A query never changes the state. |

- Use update-with-start when the workflow can be absent.
- Before the workflow returns or continues as new, wait for `workflow.all_handlers_finished()`. Otherwise a running handler is lost.

## Order for each key

Use it when the changes to one entity must apply in a fixed order, for example the changes to one cart. Otherwise each activity must be correct in each order.

- Use one entity workflow for each key. The workflow id is the key, for example `f"cart-{cart_id}"`.
- Callers send each change as an update or a signal. Start the workflow with update-with-start.
- Apply the changes one at a time. An async handler that awaits an activity lets the next handler start before it ends. Thus guard each handler with one `asyncio.Lock` of the workflow, or put each change in a list that `run` processes in order.
- An entity workflow never completes. A completed run blocks a new start with the same id. It continues as new when the history is large, after `workflow.all_handlers_finished()` and after each change in its list.
- When it applies the same change two times, the operation key must still differ. Put a change id from the caller in the input and in the key.

## Long loops

Use it when a workflow loops for a long time, or handles many small items.

- A history has a limit of about 50,000 events. Call `workflow.continue_as_new` when `workflow.info().is_continue_as_new_suggested()` is true.
- A workflow can have at most 2,000 activities or children in progress at the same time.
- For many very small items, for example one row for each click, put many items in one activity.

## Large fan-out

Use it when one job starts work for thousands of targets, for example a post to each follower of a user.

1. Split the targets into pages.
2. Start one child workflow for each page. Make its id from the id of the fan-out workflow and the page number: `f"{workflow.info().workflow_id}-page-{page}"`. An id from the page number only is the same for two posts.
3. Start at most a few hundred children, and wait for them.
4. Call `workflow.continue_as_new` with the cursor of the next page and the next page number. The page number counts over the whole fan-out, so it must not start again at 0.

## Rate limits

Use it when an activity calls a provider with a rate limit, for example an email API.

- Put these activities on their own task queue. Set `max_task_queue_activities_per_second` on its workers. Temporal applies it to the whole task queue, over all workers.
- Limit the retries with `schedule_to_close_timeout`, not `maximum_attempts`. Each `429` response uses one attempt, so a burst can use all attempts in a short time.
- Set `schedule_to_close_timeout` for the backlog and the retries, for example several hours. Keep `start_to_close_timeout` short. It limits one attempt.
- Raise a `RetryLaterError` with the `Retry-After` value. See [activities.md](./activities.md#errors-and-retries).

## Checkpoints

Use it when a long activity must continue from its last point after a retry, for example an import of a large file.

1. Before the activity enters `heartbeat_every`, load the progress from `activity.info().heartbeat_details`, with `Progress.model_validate(details[0])`. Without the load, the first heartbeat replaces the saved checkpoint with an empty one.
2. Give the service the progress object, and give `heartbeat_every` a function that returns it. Each heartbeat replaces the earlier details, so each heartbeat sends the current checkpoint.
3. Work in the process pool cannot update the progress object. Split CPU-bound work into steps, and update the checkpoint between the steps.

## Priority and fairness

Use it when some jobs must run before others, or one tenant with many jobs must not block the other tenants. These change only the order of the backlog of a task queue. They need a recent server. On a self-hosted server, fairness must also be enabled in the server configuration.

- Set `priority=Priority(priority_key=...)` on a start. A lower number runs first.
- Set `fairness_key` to the tenant id.
- When the server does not support them, use one task queue for each tier, with its own workers.
