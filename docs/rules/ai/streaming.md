# Streaming

A chat turn sends its progress to the client as events. The rules of the stream (the error event and the last event) are in [api-contract.md](../common/api-contract.md).

## Events

- The events are pydantic models with a `type` field, joined in `StreamEvent` in `decks/agents/models.py`. The client depends only on these.
- Never send a Pydantic AI type to a caller. The engine gives `TurnStep` values.
- A tool event has the name of the tool only, never its arguments or its result.
- A service or a tool that must tell the client more emits an event into the `EventSink`.

## The turn

- `ProjectRunner` starts the turn as a task and reads the sink.
- The producer never raises into the stream. It emits an `ErrorEvent`, then stores the usage and closes the sink, which adds `Done`.
- When the reader stops early, the runner cancels the task, and waits for it in a shielded scope with a time limit.
- When the turn has no text and no question, the runner sends the reply as one `Token`.

## Cancel

`TurnStream.cancel` returns when the turn stopped. When the cancel stops a tool that runs, the engine still keeps the call in the session. Its output says that the change may be saved.

## Lock

The runner does not lock. Lock the project before you call it. Over HTTP, `lock_project` does it, and a second turn gets `TurnInProgressError`. The lock is in the memory of one process: run one worker.
