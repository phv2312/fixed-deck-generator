# Streaming

A stream sends the progress of a run to the caller as events. This file covers the producer side: the event types, the event sink, the run service, and the mapper of SDK events. The contract of a stream (the last event, the error event, and the versions) is in [api-contract.md](../common/api-contract.md). The transport is not in this area.

The examples omit imports.

## Event types

- Define the events of the application as pydantic models. Give each one a `type` field with a `Literal` default. Join them in one union with a discriminator.
- A caller depends on these events only. Never send an SDK event to a caller. The SDK can change its events in a new version.

```python
class Token(BaseModel):
    """A part of the reply text."""

    type: Literal["token"] = "token"
    text: str


class ErrorEvent(BaseModel):
    """The run failed. ``code`` is a stable error code."""

    type: Literal["error"] = "error"
    code: str
    message: str


class Done(BaseModel):
    """The last event of each stream."""

    type: Literal["done"] = "done"


type StreamEvent = Annotated[Token | ErrorEvent | Done, Field(discriminator="type")]
```

## Event sink

The event sink is a queue of events for one run. Services and tools emit events. The run service reads them.

- Create one sink for each run. Put it in the run context. See [context.md](./context.md).
- `emit(event)` adds one event. `close()` adds `Done` and then the end marker. `events()` yields the events until the end marker.
- A service gets the sink through its constructor. It never returns events to its caller.

```python
class EventSink:
    """Queue of the events of one run. Services emit. The run service reads."""

    def __init__(self) -> None:
        self._queue: asyncio.Queue[StreamEvent | None] = asyncio.Queue()

    async def emit(self, event: StreamEvent) -> None:
        """Add ``event`` to the stream."""
        await self._queue.put(event)

    async def close(self) -> None:
        """Add ``Done``, then end the stream."""
        await self._queue.put(Done())
        await self._queue.put(None)

    async def events(self) -> AsyncIterator[StreamEvent]:
        """Yield the events until ``close`` is called."""
        while (event := await self._queue.get()) is not None:
            yield event
```

## The run service

The run service checks the preconditions and starts the run as a task (the producer). Then it returns the events of the sink (the consumer).

- Check the preconditions in a plain `async def`. It raises a feature error, or it returns the iterator.
- Do not check them in an `async def` that contains `yield`. Its body runs only when the caller asks for the first event. At that time the response has started.
- When only one run at a time is allowed, take the lock in the same plain `async def`. Check `locked()`, then call `acquire()`. `asyncio.Lock.acquire()` does not yield when the lock is free, so no other run can get in between. The producer releases the lock in `finally`.
- Start the producer task in the same method. Then the producer runs and releases the lock, also when nobody reads the events. Keep a reference to the task. See [coding-style.md](../python/coding-style.md).
- After the stream starts, an error never raises out of the iterator. The producer catches it and emits an `ErrorEvent`.
- For a feature error, `code` is the class name. For any other error, log it and use the code `InternalServerError`. The message rules of the error body in [api-contract.md](../common/api-contract.md) apply.
- The producer always calls `close()` in `finally`.
- When the consumer stops early, cancel the producer task. Wait for it in a shielded scope with a time limit. The server can cancel the consumer again at each `await`. Without the shield, that cancel goes through the wait into the producer and stops its cleanup.
- The shield protects the cleanup of the producer and of the services that it awaits. It does not protect a tool. The SDK runs each tool in a task of its own. When the run is cancelled, the SDK cancels that task and does not wait for it (version 0.25). Then the cleanup of a tool can still run after the producer released the lock.
- For this reason, a tool must not leave a partial change when it is cancelled. Make each change of state atomic, for example one write of the whole file. Or finish the change before the first `await` that a cancel can stop.

```python
SHUTDOWN_SECONDS = 10  # time that a cancelled run gets for its cleanup


class SupportRunner:
    async def start(self, query: str, context: TicketContext) -> AsyncIterator[StreamEvent]:
        """Take the turn lock and start the turn. Return its events."""
        lock = context.repos.turn_lock
        if lock.locked():
            raise TurnInProgressError(context.repos.ticket_id)
        await lock.acquire()  # the lock is free, so this does not yield
        task = asyncio.create_task(self._produce(query, context))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return self._stream(task, context)

    async def _stream(
        self, task: asyncio.Task[None], context: TicketContext
    ) -> AsyncIterator[StreamEvent]:
        try:
            async for event in context.sink.events():
                yield event
        finally:
            task.cancel()
            with anyio.move_on_after(SHUTDOWN_SECONDS, shield=True):
                await asyncio.gather(task, return_exceptions=True)

    async def _produce(self, query: str, context: TicketContext) -> None:
        try:
            await self._run_turn(query, context)
        except SupportError as error:
            await context.sink.emit(ErrorEvent(code=type(error).__name__, message=str(error)))
        except Exception:  # the stream must always end with `done`
            logger.error("turn_failed", exc_info=True)
            await context.sink.emit(
                ErrorEvent(code="InternalServerError", message="internal error")
            )
        finally:
            context.repos.turn_lock.release()
            await context.sink.close()
```

## Mapping SDK events

`Runner.run_streamed` yields SDK events. One mapper class converts them into the events of the application.

- `map(event)` returns one application event, or `None` for an event that the caller does not need.
- Map text deltas (`ResponseTextDeltaEvent` in a `RawResponsesStreamEvent`) to `Token`.
- Map the start and the end of a tool call to events with the tool name only. Never send the arguments or the result of a tool. They can be large or private. When the caller needs a value, a tool emits its own event through the sink.
- `ToolCallItem` has `tool_name` and `call_id`. `ToolCallOutputItem` has `call_id` but no tool name. Keep a map from `call_id` to name for the run. Create one mapper for each run.
- A run can end with no text deltas, for example when `tool_use_behavior` ends it. When no `Token` was emitted, emit the final output as one `Token`.

## Checklist

- [ ] Does the caller get only application events, never SDK events?
- [ ] Are the preconditions checked in a plain `async def`, before the iterator?
- [ ] Is the lock taken in that method, with no `await` that can yield between the check and the acquire?
- [ ] Does the producer always release the lock and call `close()`?
- [ ] Is the producer task cancelled, and is the wait shielded and limited in time?
- [ ] Does each tool leave no partial change when it is cancelled?
- [ ] Does the mapper drop tool arguments and tool results?
