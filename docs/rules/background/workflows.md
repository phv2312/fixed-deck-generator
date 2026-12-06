# Workflows

A workflow decides what to do next. An activity does the work. Temporal records each decision in a history. After a crash or a deploy, a worker replays the history and continues.

For a job of one step, see [example.md](./example.md). The examples omit imports.

## Write a workflow

```python
with workflow.unsafe.imports_passed_through():
    from app.videos.activities import VideoActivities
    from app.videos.flows import PublishInput, RenditionInput, TranscodeInput


@workflow.defn
class TranscodeVideo:
    """Make each rendition of one video, then publish the video."""

    @workflow.run
    async def run(self, params: TranscodeInput) -> None:
        keys = await asyncio.gather(
            *(
                workflow.execute_activity_method(
                    VideoActivities.transcode,
                    RenditionInput(video_id=params.video_id, resolution=resolution),
                    start_to_close_timeout=timedelta(minutes=30),
                    heartbeat_timeout=timedelta(minutes=1),
                    retry_policy=RetryPolicy(maximum_attempts=5),
                )
                for resolution in params.resolutions
            )
        )
        await workflow.execute_activity_method(
            VideoActivities.publish,
            PublishInput(video_id=params.video_id, rendition_keys=keys),
            start_to_close_timeout=timedelta(seconds=30),
            retry_policy=RetryPolicy(maximum_attempts=5),
        )
```

`asyncio.gather` is correct here because no step has an undo. For steps with an undo, see [patterns.md](./patterns.md#undo-steps).

A workflow must make the same decisions each time it replays:

- Do no I/O: no database, no HTTP, no file, no `print`. Call each I/O through `workflow.execute_activity*`.
- Use `workflow.now()`, `workflow.uuid4()`, and `workflow.random()`. Do not use `datetime.now()`, `uuid4()`, or `random`.
- Use `asyncio.sleep` or `workflow.wait_condition` to wait. In a workflow they are durable timers. A wait of 30 days is correct.
- Do not use `asyncio.TaskGroup`, `asyncio.wait`, or `asyncio.as_completed`. Their order is not fixed. Use `asyncio.gather`, `workflow.wait`, or `run_parallel` of [patterns.md](./patterns.md#undo-steps).
- Do not read settings or global state. Put each value that the workflow needs in its input.
- Log with `workflow.logger`. It does not log again during a replay.
- Keep the default sandbox on. Import the activities and the models through `workflow.unsafe.imports_passed_through()`.

## Input and output

- Give each workflow and each activity one pydantic model as input. Then you can add a field without a break.
- Put ids, storage keys, and small values in a model. Temporal limits one payload to 2 MB.
- Put large data in a `FileStorage`, and pass its key. See [../python/design-patterns/storages/](../python/design-patterns/storages/README.md).
- Never put a secret, a token, a signed URL, or personal data that is not necessary in a model. Temporal stores each input and output in the history, and its UI shows them.
- Use aware datetimes in UTC.

Temporal replays old histories with the new models. Change a model only in a compatible way:

| Change | Compatible | How |
|---|---|---|
| Add an optional field, or a field with a default | Yes | Change the model. |
| Add a required field, remove a field, rename a field, or change the type or meaning of a field | No | Add a new workflow type, for example `TranscodeVideoV2`. Keep the old type until each of its runs has finished. |

## Failures

After the last failed attempt, the workflow gets the error. A job without a status column lets it raise. A job with a status column writes the status `failed`, in its own `try`, and raises the first error again:

```python
@workflow.run
async def run(self, params: TranscodeInput) -> None:
    try:
        await self._transcode(params)
    except ActivityError:
        try:
            await workflow.execute_activity_method(
                VideoActivities.set_status,
                StatusInput(video_id=params.video_id, status="failed"),
                start_to_close_timeout=timedelta(seconds=10),
                retry_policy=RetryPolicy(maximum_attempts=5),
            )
        except ActivityError:
            workflow.logger.exception("The status write failed.")
        raise
```

- **Never return normally after a failure.** The run then ends as completed. No alert fires, and the id policy refuses a new start.
- To fail a workflow on purpose, raise `ApplicationError`, or raise the `ActivityError` again.
- **Do not raise an `AppError` in workflow code.** It fails only the workflow task, and the run stops without a failure.
- A failed status write leaves the row wrong. The [reconcile](./patterns.md#reconcile) workflow corrects it.
- When earlier steps must be undone, see [patterns.md](./patterns.md#undo-steps). To stop a running job, see [patterns.md](./patterns.md#cancel).

## Tests

- Test each workflow with `WorkflowEnvironment.start_time_skipping()`. Then a timer of 30 days takes no real time.
- Register fake activities with the same names, for example `@activity.defn(name="transcode")`.
- Test each failure path: a non-retryable activity error, the last failed retry, and the undo steps.
- Keep the replay test of [example.md](./example.md#6-tests).

## Change a workflow

A workflow that runs during a deploy replays with the new code. A change that adds, removes, or reorders a step breaks its replay. A change to the inside of an activity does not.

1. Guard the change with `workflow.patched("<change id>")`. Keep the old branch until no run that started before the change is running.
2. Then replace `workflow.patched` with `workflow.deprecate_patch("<change id>")`, and remove the old branch.
3. Remove the `deprecate_patch` call when no run with the patch marker is running.

With each change, increase the version in the history file name of the test, for example `send_receipt-v2.json`, and run the tests once with `SAVE_HISTORIES=1`. Keep the old files. The replay test then runs the old histories against the new code.

## Checklist

- [ ] Does the workflow do no I/O, and use the workflow functions for time, ids, and random values?
- [ ] Is each input one pydantic model with ids and small values, and no secret?
- [ ] Does each failure path raise again, and never return normally?
- [ ] Is each step change behind `workflow.patched`, and does the replay test pass?
