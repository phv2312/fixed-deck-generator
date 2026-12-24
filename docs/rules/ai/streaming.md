# Streaming

A chat turn sends its progress to the client as events. The rules of the stream (the error event and the last event) are in [api-contract.md](../common/api-contract.md).

## Events

- The events are pydantic models with a `type` field, joined in `StreamEvent` in `decks/agents/models.py`. The client depends only on these.
- Never send a Pydantic AI type to a caller. `ClientEvents` in `decks/agents/events.py` turns them into events of the app.
- A tool event has the name of the tool only, never its arguments or its result.
- A tool that must tell the client more calls `ctx.emit` with a `CustomEvent`, and `ClientEvents` maps it. A service does not emit.

## The turn

- `ProjectRunner` starts the turn as a task. The task reads `run_stream_events` and sends the events of the app into a memory stream, which the caller reads.
- The producer never raises into the stream. It emits an `ErrorEvent`, then stores the usage, sends `Done` and closes the stream.
- When the reader stops early, the runner cancels the task, and waits for it in a shielded scope with a time limit.

## Cancel

The cancel of a turn does not stop the writers that it started. The user stops them with `POST …/run/cancel`.

## Lock

The runner does not lock. Lock the project before you call it. Over HTTP, `lock_project` does it, and a second turn gets `TurnInProgressError`. The lock is in the memory of one process: run one worker.
