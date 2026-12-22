# Sessions

The chat history of a project is `chat.json`. `ChatRepository` is its `Session`: `get_items` and `add_items`.

- The stored items are dictionaries (`Item`) in a format that the app owns. Do not store the types of a library.
- Only `engine/pydantic_history.py` converts items into messages of Pydantic AI.
- A stored project must still open. Read old items, and leave out a kind that you do not use.
- Keep each tool call together with its output: a model service rejects half a pair. Write both in one `add_items`.
- Limit the history: a turn loads `DECKS_HISTORY_LIMIT` items, and `ChatHistory.trimmed` shortens the tool outputs of earlier turns. The turn in progress does not change.
