# AI rules

These rules are for code that runs LLM agents. They build on the [Python rules](../python/README.md). The agents, tools, and engine are types of the app, in `decks/agents/engine/contract.py`. `PydanticEngine` implements the engine with Pydantic AI, for Claude and for Azure OpenAI.

| Rule | Apply it when |
|---|---|
| [agents.md](./agents.md) | You add an agent, or you change the engine or a model. |
| [context.md](./context.md) | You change the context of a run. |
| [tools.md](./tools.md) | You add a tool, or you change how a tool reports a failure. |
| [streaming.md](./streaming.md) | You change the events of a chat turn. |
| [sessions.md](./sessions.md) | You change the chat history. |

The contract of a stream is in [api-contract.md](../common/api-contract.md).

## Layout

```
decks/agents/
  engine/          # the contract, and the engine on Pydantic AI
  runner.py        # runs one chat turn
  context.py       # the context of a turn
  events.py        # the event sink
  models.py        # the events that the client gets
  tool_errors.py   # what the model reads about a failed call
  tape.py          # records the answers of an engine
  <feature>/       # factories.py, tools.py, services/, templates/
```

## Layer direction

```
entry point  →  runner, services  →  factories, tools  →  services  →  repositories, models
```

- Only `decks/agents/engine/` imports `pydantic_ai`. All other code uses the types of `contract.py`.
- A tool calls services. A service never imports a tool or the runner.
- The run context is a leaf. See [context.md](./context.md).

## Checks

Run the checks of the [Python rules](../python/README.md). `uv run lint-imports` checks the import rules above. Also check this item:

- No automated test calls a real model.
