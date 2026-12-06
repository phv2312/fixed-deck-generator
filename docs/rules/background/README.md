# Background work rules

These rules cover work that runs outside the request. The one tool for it is Temporal. They build on the [Python rules](../python/README.md) and the [Backend rules](../backend/README.md).

## Reading paths

Read the files of your task in this order. The numbers are lines, with code.

| Task | Read |
|---|---|
| The repo has no Temporal yet (one time) | [setup.md](./setup.md) (111). Copy [setup-code.md](./setup-code.md) without reading it. |
| Send an email after a request | [example.md](./example.md) (189) |
| A request writes a row, then sends an email, for example a signup | [example.md](./example.md) (189), [example-signup.md](./example-signup.md) (143), the [reconcile rules](./patterns.md#reconcile) up to "With a status column" (22) |
| Call another API after a request | [example.md](./example.md) (189), [activities.md#idempotency](./activities.md#idempotency) (27) |
| A process of many steps, for example transcode a video | [example.md](./example.md) (189), [workflows.md](./workflows.md) (118), [activities.md](./activities.md) (122) |
| A job with a status column, for example "processing" | The row of your task, plus [starting.md#after-a-database-write](./starting.md#after-a-database-write) (12) and the [reconcile rules](./patterns.md#reconcile) except "Without a status column" (27) |
| A job later or on a schedule | [starting.md#later-and-on-a-schedule](./starting.md#later-and-on-a-schedule) (16) |
| Any other problem | The table of [patterns.md](./patterns.md). Read only the section of your problem. |

## Choose a tool

| Shape of the work | Tool |
|---|---|
| Short work after one response. Loss on a crash is acceptable, for example a cache warm-up. | `BackgroundTasks`. See [../backend/middleware.md](../backend/middleware.md). |
| Work that must not be lost: one job, many steps, work for other features, timers, schedules. | A Temporal workflow. |
| A very large stream of small events that many consumers read and replay, for example the clicks of a URL shortener. | Not covered yet. Use a log, for example Kafka. |

- Do not add a message broker or a task queue library (RabbitMQ, SQS, Celery). Temporal does that work.
- A job of one step is a workflow with one activity. Do not write a second mechanism for it.

## Terms

| Term | Meaning |
|---|---|
| Workflow | The code that decides the steps of one job. Temporal keeps its state through crashes and deploys. |
| Activity | One step that does I/O. Temporal retries it. |
| Workflow id | The name of one job, made from the business key, for example `receipt-{order_id}`. At most one run of an id is in progress. |
| Task queue | The name that the workers poll. A start sends the job to one task queue. |
| Worker | A process that polls a task queue and runs workflows and activities. |
| History, replay | The events of one run. To get the state back, a worker runs the workflow code again on the history. |
| Workflow task | One run of the workflow code on new events. A bug in the code fails the task, not the workflow. |
| Operation key | A unique key of one write. A second write with the same key does nothing. |
| Workflow first, row first | Two ways to start a workflow from a request that writes a row. See [starting.md](./starting.md#after-a-database-write). |
| Reconcile | A scheduled workflow that finds rows with no workflow or no final status, and repairs them. |
| Undo step | An activity that removes the effect of an earlier step after a later step fails. |
| Entity workflow | One long workflow for one key, for example one cart, that applies its changes in order. |
| Schedule | A Temporal object that starts a workflow again and again, for example each night. |

## Stack

The stack is a Temporal server (self-hosted or Temporal Cloud), the Temporal Python SDK (`temporalio`) 1.37 or later with the pydantic data converter, and PostgreSQL for the data of the app.

## Checks

Run the checks of the [Python rules](../python/README.md) and the [Backend rules](../backend/README.md). Also check these items:

- Each activity has a test that runs it two times with the same input and asserts one effect.
- Each activity call sets `start_to_close_timeout`. Each call, except an undo, sets a limit on the attempts.
- The replay test of [example.md](./example.md#6-tests) passes.
- The import contracts of [setup-code.md](./setup-code.md#import-contracts) pass.

These topics are not covered yet: event logs such as Kafka, and a status resource for a long job that a client polls.
