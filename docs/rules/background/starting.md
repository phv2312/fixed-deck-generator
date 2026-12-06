# Start a Workflow

These rules tell where, when, and how to start a workflow. They make a start safe to repeat, and they keep the database and Temporal consistent.

For a full example of a start, see [example.md](./example.md#2-start-the-workflow). The examples omit imports.

## Ids and policies

- Make the workflow id from the business key, for example `f"receipt-{order_id}"`. Never use a random id. A random id makes each repeated start a new run.
- Start with `id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING`. A second start while the workflow runs returns the running workflow.
- Start with `id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY`. The default policy allows a duplicate.
  - A start after a success raises `WorkflowAlreadyStartedError`. Treat that error as a success.
  - A start after a failure runs the workflow again. This is the replay after a fix.
  - A start after a cancel, a terminate, or a timeout also runs the workflow again. When a cancel must be final, check the `cancelled` row before the start.
- Temporal keeps a closed run only for the retention period of the namespace, for example 7 days. After that, a start with the same id runs again, so the activities must still be idempotent.
- Check the retention with `temporal operator namespace describe`. A new namespace can have a retention of 1 day.
- Set the task queue from the constant in the `flows.py` of the feature.
- When a second job for the same key is legitimate, see [patterns.md](./patterns.md#a-second-job-for-the-same-key).

## Where to start

Start a workflow only from an entry point: an endpoint, a CLI command, an activity, or another workflow. A service never starts a workflow.

- An endpoint gets the Temporal `Client` from a request dependency. See [setup.md](./setup.md#container).
- A workflow starts a workflow of the same feature as a child workflow. Await `workflow.start_child_workflow`, so that the child exists before the parent continues.
- To start work in another feature, see [patterns.md](./patterns.md#other-features).

## After a database write

A request that writes to the database and starts a workflow writes to two systems. One can fail after the other succeeds. Use one of these two methods.

**Workflow first (the default).** The endpoint starts the workflow and writes nothing. The first activity writes the row. The id needs a key before the write, for example an id that the client sends.

**Row first.** Use it when the response must contain the committed row, for example a signup that returns the user. See the code in [example-signup.md](./example-signup.md).

1. The service commits the row.
2. After the commit, the endpoint starts the workflow with an id from the row id. **Never start the workflow before the commit.** A rollback then leaves a workflow for a row that does not exist.
3. A crash between step 1 and step 2 leaves a row with no workflow. Thus run a [reconcile](./patterns.md#reconcile) workflow.

## Later and on a schedule

| Need | Use |
|---|---|
| Run one job later, for example a reminder in 24 hours | `start_delay=timedelta(hours=24)` on `start_workflow`. |
| Wait inside a process, for example delete an account 30 days after the request | `asyncio.sleep` in the workflow. |
| Run a job again and again, for example a cleanup each night | A Temporal schedule. |

Rules for schedules. The code is in [setup-code.md](./setup-code.md#schedules).

- Create and update the schedules in code with `ensure_schedules`. Call it from a deploy command, and run the command at each deploy.
- Start each schedule id with the name of the app, for example `f"{APP_NAME}-cleanup"`. `ensure_schedules` deletes each schedule with that prefix that is not in the code. Otherwise a removed schedule continues to start runs.
- Do not use the `cron_schedule` argument of `start_workflow`. A schedule can pause, run once by hand, and fill gaps.
- Use the overlap policy `ScheduleOverlapPolicy.SKIP` for a cleanup or a reconcile job. Then a slow run does not start a second run at the same time.
- A scheduled workflow is idempotent. A schedule can run it again after a gap.

## A caller that waits

- For a result in a few seconds, send an update and wait for its result. Use update-with-start when the workflow can be absent. See [patterns.md](./patterns.md#signals-updates-and-queries).
- For a longer job, the endpoint returns the workflow id. The client asks for the status again later.
- A status page reads the status from the database, not from a query. A query needs a running worker.

## Tests

- Test that a second start with the same id gives no second run.
- Test that a start after a success raises `WorkflowAlreadyStartedError`, and that the caller treats it as a success.

## Checklist

- [ ] Does the workflow id come from the business key, with the two id policies?
- [ ] In a row-first start, does the start come after the commit, and is there a reconcile workflow?
- [ ] Is each recurring job a Temporal schedule that `ensure_schedules` creates?
