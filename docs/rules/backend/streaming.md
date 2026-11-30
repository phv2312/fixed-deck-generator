# Streaming Responses (SSE)

This rule covers endpoints that send events with server-sent events. The contract of a stream is in [api-contract.md](../common/api-contract.md). The endpoint rules are in [fastapi.md](./fastapi.md). The examples omit imports.

## Endpoint

1. The endpoint awaits one service method. The method checks the preconditions and returns an async iterator of events. A failed precondition raises an `AppError`. The error handler then sends a normal error response.
2. The endpoint returns a `StreamingResponse` with `media_type="text/event-stream"`.
3. An encoder class converts each event to a frame.

```python
STREAM_HEADERS: Final[Mapping[str, str]] = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


@router.post(
    "/{ticket_id}/messages",
    summary=TicketDocs.SEND.summary,
    description=TicketDocs.SEND.description,
    response_class=StreamingResponse,
    responses=TicketResponses.SEND,
)
async def send_message(
    ticket_id: TicketId, body: MessageCreate, turns: TurnServiceDep
) -> StreamingResponse:
    """Run one turn and stream its events."""
    events = await turns.start(ticket_id, body.message)
    return StreamingResponse(
        ServerSentEvents(events), media_type="text/event-stream", headers=STREAM_HEADERS
    )
```

- Do not check a precondition inside the iterator. `StreamingResponse` sends the status before it reads the first event.
- `Cache-Control: no-cache` stops caches from holding the stream. `X-Accel-Buffering: no` stops a proxy such as nginx from buffering it.

## Frames

- Send one event in one frame: `event: <type>`, then `data: <JSON>`, then a blank line.
- Write the JSON on one line. Do not indent it. A line break in `data` ends the field.
- The event models are pydantic models with a `type` field.

```python
class ServerSentEvents:
    """Encode events as ``text/event-stream`` frames."""

    def __init__(self, events: AsyncIterator[StreamEvent]) -> None:
        self._events = events

    def __aiter__(self) -> AsyncIterator[str]:
        return self._encode()

    async def _encode(self) -> AsyncIterator[str]:
        async for event in self._events:
            yield f"event: {event.type}\ndata: {event.model_dump_json()}\n\n"
```

## Errors and disconnects

- The producer of the events sends the error event and the last event. The encoder does not catch errors.
- Starlette cancels the iterator when the client disconnects only when the server reports an ASGI spec version below 2.4 (Starlette 1.10). Uvicorn reports 2.3. With a server that reports 2.4 or later, Starlette finds the disconnect only when a send fails.
- When a stream can be idle for a long time, send a comment frame (`: ping`) at a fixed interval. Then a send finds a closed connection, and a proxy does not close an idle stream.
- A middleware must not read or buffer the body of a stream.

## Clients

A browser `EventSource` sends only `GET`. It cannot set the `Authorization` header, and [api-contract.md](../common/api-contract.md) forbids a token in the query. It also does not call `onmessage` for a frame with an `event:` field. Thus the client reads the stream with `fetch`, or with a library that does.

## Documentation

Document the stream with a `text/event-stream` example. See `StreamExample` in [openapi.md](./openapi.md). List the errors that the endpoint can raise before the stream starts.

## Tests

- Replace the service with a fake that returns fixed events. Use a dependency override. See [fastapi.md](./fastapi.md).
- Read the response text. Split it into frames. Assert the event types in order, and that the last one is the end event.
- Test that a failed precondition gives the error status and the error body, not a stream.

```python
class ScriptedTurnService:
    """Stand in for the turn service: return the given events."""

    def __init__(self, events: list[StreamEvent]) -> None:
        self._events = events

    async def start(self, ticket_id: str, message: str) -> AsyncIterator[StreamEvent]:
        """Return the scripted events."""
        return self._yield()

    async def _yield(self) -> AsyncIterator[StreamEvent]:
        for event in self._events:
            yield event
```

## Checklist

- [ ] Are the preconditions checked before the `StreamingResponse` is created?
- [ ] Does each frame hold one event with one-line JSON?
- [ ] Do the headers stop caching and proxy buffering?
- [ ] Does a long idle stream send a heartbeat comment?
- [ ] Is there a test for the frames and a test for a failed precondition?
