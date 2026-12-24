# Sessions

The chat of a project is one conversation of Pydantic AI, in `conversation.json`. `ConversationRepository` is its `ConversationStore`. Its id is the project id.

- Load the conversation, run the agent with it, and save it, also when the run fails.
- Set `conversation.usage = RunUsage()` before a run, so that the limits and the meter count one turn.
- Limit what the model gets: a turn loads `DECKS_HISTORY_LIMIT` entries, and `TrimOldOutputs` shortens the tool outputs of earlier turns.
- Lock the project around a turn. The store refuses a write from a stale copy.
