# Agents and Models

## Agents

- Write one factory for each agent: `build_<name>_agent(model, ...)`, in `factories.py` of the feature. It returns a `pydantic_ai.Agent`.
- Build each agent one time, in the `Container`. All runs share it.
- For instructions that need values of the run, give `instructions` an async function of `RunContext`. See [templates.md](../python/templates.md) for the prompts.
- Set `output_type` to a pydantic model when the caller needs structured data. Do not parse the text. Use `ToolOutput` for a tool that ends the turn.
- State that the model reads on each turn is an `@agent.state`, with the authority of who wrote it.

## Capabilities

Put behavior that wraps a run (logs, limits, budget, events) in a capability, not in a caller. Shared ones are in `decks/agents/capabilities.py`.

## Models

`AgentModels` builds the models of Claude and Azure OpenAI. Only the `Container` calls it.

## Failures

- A caller catches `ModelRunError` (permanent) and `ModelUnavailableError` (can pass), which `RunErrors` raises. It does not catch errors of a client library.
- Do not trust the reply of the model. Check the result in code, and raise `ModelRetry` to ask again. Limit the tries with a named cap.
- Add the tokens of each run to a `UsageMeter`, also of a failed run (`add_failed`).
