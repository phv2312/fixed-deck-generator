# AI rules

These rules are for code that runs LLM agents. They build on the [Python rules](../python/README.md). The reference stack is the OpenAI Agents SDK (`openai-agents`). These rules match version 0.25 of the SDK. A rule that depends on the SDK version says so.

| Rule | Apply it when |
|---|---|
| [agents.md](./agents.md) | You add an agent, a run service, a model, or a `RunConfig`. |
| [context.md](./context.md) | You add or change a run context class. |
| [tools.md](./tools.md) | You add a tool, or you change how a tool reports a failure. |
| [streaming.md](./streaming.md) | You send the progress of a run to a caller as events. |
| [sessions.md](./sessions.md) | You keep the conversation history of an agent. |
| [testing.md](./testing.md) | You test an agent, a tool, a stream, or a session. |

The transport of a stream, for example server-sent events, is not part of this area. The contract of a stream is in [api-contract.md](../common/api-contract.md).

These topics are not covered yet: handoffs, guardrails, tracing, evaluations, human approval of tool calls, and MCP servers. Add a rule file when the first real need appears.

## Layout

Add these items to the feature layout of [modular-design.md](../python/modular-design.md). When a file grows too large, make it a package.

```
<app>/<feature>/
  runner.py        # the run services: they run the agents
  factories.py     # one factory for each agent
  context.py       # the run context classes
  tools.py         # the tools and the tool failure function
  events.py        # the event sink and the SDK event mapper
  sessions.py      # the session store and the history filter
  templates/       # the prompts
```

## Layer direction

```
entry point  →  run services  →  factories, tools  →  services  →  repositories, models
```

- A run service starts an agent run. The runner of a turn is a run service. A service that runs a sub-agent is a run service too.
- Only a run service calls `Runner`. Only a run service and the Container import the agent factories.
- A tool calls services. A service never imports a tool, a factory, or a run service.
- The run context is a leaf. A service can import it for `from_context`. The context imports no service. See [context.md](./context.md).
- `models.py` and `exceptions.py` never import the SDK.

## Checks

Run the checks of the [Python rules](../python/README.md). Also check these items:

- An import-linter `forbidden` contract stops `models` and `exceptions` from importing the external package `agents`. Set `include_external_packages = True`. See [tooling.md](../python/tooling.md).
- Each tool sets `failure_error_function`. See [tools.md](./tools.md).
- Each call to `Runner.run` or `Runner.run_streamed` sets `max_turns` from a named constant. See [agents.md](./agents.md).
- No test calls a real model. See [testing.md](./testing.md).
