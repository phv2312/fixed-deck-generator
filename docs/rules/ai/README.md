# AI rules

These rules are for code that runs LLM agents. They build on the [Python rules](../python/README.md). The agents are [Pydantic AI](https://ai.pydantic.dev) agents, in `decks/agents/`. Use what Pydantic AI and its Harness give before you write your own.

| Rule | Apply it when |
|---|---|
| [agents.md](./agents.md) | You add an agent, or you change a model. |
| [context.md](./context.md) | You change the context of a run. |
| [tools.md](./tools.md) | You add a tool, or you change how a tool reports a failure. |
| [streaming.md](./streaming.md) | You change the events of a chat turn. |
| [sessions.md](./sessions.md) | You change the chat history. |

The contract of a stream is in [api-contract.md](../common/api-contract.md).

## Layout

```
decks/agents/
  llm.py           # builds the models
  capabilities.py  # what several agents do around a run
  runner.py        # runs one chat turn
  context.py       # the context of a turn
  events.py        # custom events and their client form
  models.py        # the events that the client gets
  tool_errors.py   # what the model reads about a failed call
  <feature>/       # factories.py, tools.py, services/, templates/
```

## Layer direction

```
entry point  →  runner, services  →  factories, tools  →  services  →  repositories, models
```

- Models, storages, settings and limits do not import `pydantic_ai`.
- A tool calls services. A service never imports a tool or the runner.
- The run context is a leaf. See [context.md](./context.md).

## Checks

Run the checks of the [Python rules](../python/README.md). `uv run lint-imports` checks the import rules above. Also check this item:

- No automated test calls a real model. Use `ScriptedModel` of `tests/smoke/scripted.py`. The tests of `tests/live/` are the exception: they run only with `-m live`.
