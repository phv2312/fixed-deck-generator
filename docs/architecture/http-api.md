[← Architecture](README.md)

# HTTP API

The HTTP API is a thin layer over the agent layer. It lives in `decks/api/`. It follows the [backend rules](../rules/backend/README.md) and the [API contract](../rules/common/api-contract.md). The domain code does not import it.

Run it with `uv run uvicorn decks.api.main:create_app --factory`. Swagger at `/docs` describes each endpoint, its fields and its errors. This page gives only the picture that Swagger cannot give.

## From idea to deck

A client makes these calls in this order.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as HTTP API
    C->>A: create a project
    loop until the plan is complete
        C->>A: chat message
        A-->>C: events, often with a question
    end
    C->>A: read the plan
    C->>A: approve the plan
    C->>A: chat message that asks for the deck
    A-->>C: progress events
    C->>A: read the deck and the slide pages
    C->>A: edit the deck
```

The approval does not build the deck. The next chat message does. All paths start with `/api/v1`.

## Layout

Each feature is one folder in `decks/api/`.

| Feature | Job |
|---|---|
| `projects/` | List, create, read and delete projects. |
| `chat/` | Send a message, read the history, read a large tool value. |
| `plan/` | Read and approve the plan. |
| `deck/` | Read the built deck, edit elements, add and delete slides. |
| `templates/` | List and preview sample slides. It needs no project. |
| `uploads/` | Upload the pictures of a project, list them and read them. |
| `usage/` | Read the token usage of a project, and change its budget. |

A feature has these layers. A layer can import the layers below it, not the layers above it. `uv run lint-imports` checks this.

| Layer, top first | Job |
|---|---|
| `router` | The endpoints. |
| `deps`, `openapi` | Create the services. Hold the Swagger texts. |
| `payloads` | Request and response bodies. |
| `services` | The work of the feature. |
| `models`, `exceptions` | Data and errors of the feature. |

The files at the root of `decks/api/` hold the shared parts: app, routes, errors and middlewares.

## One write at a time

Each request that writes a project takes the lock of that project (`ProjectLock`). Reads and other projects are not blocked.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as HTTP API
    participant S as Feature service
    C->>A: write request
    alt the project is locked
        A-->>C: 409 TurnInProgressError, with no wait
    else the project is free
        A->>A: lock the project
        A->>S: run the change
        S-->>A: result
        A-->>C: response
        A->>A: unlock the project
    end
```

A chat turn holds the lock until its stream ends. See [one chat turn](agent-layer.md#one-chat-turn). The locks are in the memory of one process. Thus run one worker.

## Errors

- Each error response has the same body: `code`, `message` and `details`.
- A known failure is an `AppError` (`decks/exceptions.py`). The class name is the `code`. `STATUS_CODE` is the HTTP status.
- An error with a status of 500 or more has a generic message.
- An unexpected exception also gives this body, with status 500. That response has no `X-Request-ID` header and no CORS headers. Thus a browser client cannot read it.
- In a chat stream, a failure during the turn is an `error` event. A missing project or a running turn gives 404 or 409 before the stream starts.

## What a client must know

**Chat**

- The event types are those of `StreamEvent` in `decks/agents/models.py`. The last event is always `done`.
- The history has only a preview of each tool value. Load the full value from its `url`.
- The history does not store tool failures or timing. A failed call that the agent corrected shows as `done`.
- The answer to a question is the next chat message.

**Token budget**

- `GET …/usage` gives the budget, the tokens used and left, and `exceeded`. `PUT …/usage/budget` changes the budget of one project. It takes the project lock.
- A chat turn that used tokens ends with a `usage` event before `done`. A client can also read the usage again after an AI edit or an upload, which use tokens outside the chat.
- A project that used its budget answers a chat message and an AI edit with 409 `TokenBudgetExceededError`. A change of the budget is also refused with 409 `TurnInProgressError` while a chat turn, an upload or an AI edit runs. A client branches on `code`. A new budget removes the block at once.
- `cached_input` is a part of `input`. `total` is `input` plus `output`.

**Pictures**

- Upload one PNG, JPEG, or WebP file for each request. An upload takes the project lock, so upload files one at a time and not during a chat turn.
- The server rewrites the picture without metadata. The longest side is at most 1920 pixels. A WebP picture becomes a PNG.
- The model writes the description (`alt`) during the upload. If it fails, `alt` is the file name.
- To mention a picture, write `@<id>` in a chat message, for example `@u1`.
- The API cannot delete a picture or change its `alt`.

**Plan**

- Approval works only before the plan is approved. A built project cannot go back.
- Before approval, ask for a change of the plan with a chat message.

**Deck**

- Each edit is saved at once. Send `base_revision` to protect against a stale edit (409 `StaleDeckRevisionError`).
- Each slide has its own `revision`, a hash of its content. It is also the `ETag` of the slide page. Reload a slide only when it changes.
- Each element in the slide page has `data-element-id`. For a line or a polygon, draw the selection box from `x, y, w, h`, not from the DOM.
- To change the rows of a table, send the whole `rows` list with the new `highlight_row` and `highlight_col`. A new or removed row or column sizes the table again.
- A layout issue never blocks an edit. The response lists it in `issues`.
- The API cannot move or duplicate a slide.
- An image has no `alt` field.

For the AI edit and for adding or deleting a slide, see [agent layer](agent-layer.md).

## Security guards

Do not remove these.

| Guard | Reason |
|---|---|
| A project id matches `[A-Za-z0-9][A-Za-z0-9_-]{0,63}`. | An id cannot leave the projects folder. |
| An image `src` that a client sends is an `http(s)` URL or a `data:image` URI. | A client cannot name a file of the server. |
| The API renders slides with `read_files=False`. | A model can write a `src`. The renderer must not read a server file for it. |
| An upload is checked by its content, its size, and its pixel count, and then written again. | The file name and the content type are not trusted. Metadata does not stay. |
| An uploaded picture has a `sandbox` Content-Security-Policy and `nosniff`. | A browser does not run the file. |
| A tool value has a `sandbox` Content-Security-Policy and `nosniff`. | A script in an SVG cannot run. |

## Settings

`Settings` has `title`, `cors_origins`, `json_logs`, `token_budget` (512,000 tokens for each new project), `upload_max_bytes` (10 MB) and `upload_max_count` (20 for each project). Variables use the prefix `DECKS_`. The default of `cors_origins` is the Vite dev server, `http://localhost:5173`.
