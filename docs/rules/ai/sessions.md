# Sessions

A session keeps the conversation items of an agent between runs. The SDK loads the items before a run and adds the new items after it.

## A session is a repository

- Implement `SessionABC` in a repository class: the attribute `session_id`, and the methods `get_items`, `add_items`, `pop_item`, and `clear_session`. Follow the Repository pattern in [repository.md](../python/design-patterns/repository.md). The class gets its store through the constructor.
- Keep the signatures of `SessionABC`. When a signature breaks a rule, for example the keyword-only rule, write a comment that gives the reason.
- Give the session to the run with `session=`. Do not build the input history yourself.
- The stored items have the format of the SDK. Treat this format as dependent on the SDK version. Keep a test with stored items. Then an SDK update that changes the format fails in tests.

## Size of the history

Each run sends the history to the model. Limit its cost.

- Set `SessionSettings(limit=...)` in the `RunConfig`. See [agents.md](./agents.md) for the `RunConfig`.
- To change the input of each model call, set `call_model_input_filter` in the `RunConfig`. Write it as a class with `__call__`. It gets a `CallModelData` and returns a `ModelInputData`.
- The filter never changes the items of the turn in progress.

## One run at a time

Two runs on the same session at the same time corrupt the history.

- Keep one lock for each session id.
- When the lock is held, raise a feature error at once, for example `TurnInProgressError`. Do not wait. Over HTTP, it is the conflict status of [api-contract.md](../common/api-contract.md).
- Take the lock before the stream starts. See [streaming.md](./streaming.md).
- After a cancel, the lock can be free while a tool of the cancelled run still runs. See [streaming.md](./streaming.md).
- An `asyncio.Lock` protects one process only. When the application runs more than one worker, use a lock in the database or in a shared cache.

## Checklist

- [ ] Is the session a repository with the attributes and methods of `SessionABC`?
- [ ] Does the run get the session with `session=`?
- [ ] Is there a test with stored items?
- [ ] Does the `RunConfig` limit the history?
- [ ] Does the history filter leave the turn in progress as it is?
- [ ] Is a second run on the same session rejected at once?
