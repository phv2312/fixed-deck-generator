from typing import ClassVar

from decks.api.openapi import RouteDoc


class ChatDocs:
    SEND: ClassVar[RouteDoc] = RouteDoc(
        "Send a chat message",
        "Send one user message and stream the answer as server-sent events. Each event has "
        "`event: <type>` and a JSON `data` line. The types are `run_started`, `status`, `token`, "
        "`tool_started`, `tool_finished`, `question`, `plan_updated`, `slide_ready`, "
        "`deck_ready`, `usage`, `error` and `done`. A `slide_ready` event has the "
        "HTML of one written slide, for a preview; the deck is saved only at `deck_ready`. The "
        "`usage` event comes at the end of the turn and has the tokens of the project. The last "
        "event is always `done`. A failure during the turn arrives as an `error` event, not as "
        "an HTTP error. When a turn already runs, the answer is 409 `TurnInProgressError`. When "
        "the project used its token budget, the answer is 409 `TokenBudgetExceededError`. If the "
        "client closes the connection, the turn stops.",
    )
    HISTORY: ClassVar[RouteDoc] = RouteDoc(
        "Read the chat history",
        "Return the whole chat, oldest message first. An assistant message lists the tool calls "
        "of its turn. A call has its name and status. `pending_question` is the question that "
        "waits for an answer. Send the answer as the next chat message.",
    )
