# Agents and Engines

An agent is configuration: an `AgentSpec`. An `Engine` runs it.

## Agents

- Write one factory for each agent: `build_<name>_agent()`, in `factories.py` of the feature. It returns an `AgentSpec`.
- An `AgentSpec` has no model and no client. Thus all runs share it.
- For instructions that need values of the run, give `instructions` an async function of the context. See [templates.md](../python/templates.md) for the prompts.
- Set `output_type` to a pydantic model when the caller needs structured data. Do not parse the text.
- Set `stop_at` to the tools that end a turn when they work.

## Engines

The `Container` builds the engines, with `PydanticEngine.claude` or `PydanticEngine.azure`. A service gets an `Engine` through its constructor. It does not know the model service.

| Work | Call |
|---|---|
| One answer of an agent without tools | `Engine.ask` |
| A chat turn with tools | `Engine.stream` |

- A new difference between the model services goes into `PydanticEngine`, not into a caller.
- `stream` sets `max_turns`, the limit of model calls. Take it from a named cap in `decks/limits.py`.
- Read a `TurnStream` to its end, or `cancel` it.

## Failures

- An engine raises `ModelRunError` for a permanent failure, and `ModelUnavailableError` for one that can pass. A caller catches these, never an error of a client library.
- Do not trust the reply of the model. Check the result in code.
- When code asks again, limit the tries with a named cap.
- Add the tokens of each run to a `UsageMeter`, also of a failed run (`add_failed`).
