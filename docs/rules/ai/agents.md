# Agents and Runs

An agent is configuration: a name, instructions, and tools. A run is one call of the agent loop. Keep the two apart. Create the agents one time. Create a new context for each run.

The examples use a support desk. They omit imports.

## Agent factories

- Write one factory for each agent: `build_<name>_agent()`. It returns `Agent[ContextT]`.
- The factory never creates a client, a model, or reads an API key. See "One owner for the model" below.
- Give the tools as one list constant of the feature, for example `TICKET_TOOLS`.
- A factory has no owned-class parameter, so it is exempt from [oop.md](../python/oop.md).

### Instructions

- Render static instructions from a template one time, in the factory. See [templates.md](../python/templates.md).
- When the instructions need values of the run, give `instructions` a function `(ctx, agent) -> str`. The function renders the template with values from `ctx.context`. Then all runs can share the agent.

```python
def build_triage_agent() -> Agent[TicketContext]:
    """Create the agent that sorts a new ticket."""
    prompts = AgentPrompts()
    return Agent[TicketContext](
        name="triage",
        instructions=prompts.triage_for,
        tools=list(TICKET_TOOLS),
    )
```

`AgentPrompts.triage_for(ctx, agent)` reads the ticket from `ctx.context` and renders the template.

## One owner for the model

`RunConfig.model` overrides the model of each agent. Set the model in one place only.

- By default, the Container sets the model in the `RunConfig`. The factories do not set a model.
- When one agent needs a different model, do not set `RunConfig.model`. Then give each factory its model as a required argument.

The Container creates the model client, the `Model`, and one `RunConfig`. See [dependency-injection.md](../python/dependency-injection.md).

- Put each value of the `RunConfig` in it: the model, `model_settings`, `session_settings`, `call_model_input_filter`, and the tracing setting.
- Take the values from `Settings`. The Container does not read environment variables.
- Give the same `RunConfig` to each run of the application. Do not build one in a service.

```python
class Container:
    @cached_property
    def model(self) -> Model:
        return OpenAIResponsesModel(model=self._settings.llm.model, openai_client=self.llm_client)

    @cached_property
    def run_config(self) -> RunConfig:
        return RunConfig(
            model=self.model,
            session_settings=SessionSettings(limit=self._settings.history_limit),
            call_model_input_filter=HistoryTrimmer(),
        )
```

## Run services

A run service starts an agent run. Callers never build an agent and never call `Runner` directly.

- A run service gets its agents and the `RunConfig` through the constructor. The Container creates them one time. An agent holds no state of a run, so all runs can share it.
- When the state selects the agent, the run service owns the choice in one method, for example `agent_for(status)`.
- Set `max_turns` on each run from a named constant. One turn is one model call. The SDK raises `MaxTurnsExceeded` when a run needs more.

```python
MAX_TURNS = 20  # model calls in one user turn


class SupportRunner:
    """Run one turn of a ticket. It owns the agents. Callers never build them."""

    def __init__(
        self, triage: Agent[TicketContext], resolver: Agent[TicketContext], run_config: RunConfig
    ) -> None:
        self._triage = triage
        self._resolver = resolver
        self._run_config = run_config

    def agent_for(self, status: TicketStatus) -> Agent[TicketContext]:
        """Return the agent that owns ``status``."""
        return self._triage if status is TicketStatus.NEW else self._resolver
```

## Ending a run

- By default, a run ends when the model replies with text.
- A run can also end when one tool saved its result. For this, set `tool_use_behavior` to a function that returns `ToolsToFinalOutputResult`. End the run only when the save succeeded. A failed call goes on, so that the model can correct it.
- When the caller needs structured data, set `output_type` to a pydantic model. Do not parse the reply text.

## Failures of a run

- A run can fail because of the model service, `MaxTurnsExceeded`, or a defect. Catch these errors at one boundary: the run service. Convert them into a feature error. Log the error one time. See [logging.md](../python/logging.md).
- Do not trust the reply of the model. Check the result in code. For example, read the saved item again. Raise a feature error when nothing changed.
- When code finds a problem in the result, it can run the agent again. Put the problem in the input. Limit the number of extra runs with a named constant.

## Checklist

- [ ] Does each agent have a factory? Do only run services and the Container use it?
- [ ] Is the model set in one place only?
- [ ] Do instructions with values of the run use a function, so that the agent is shared?
- [ ] Does each run set `max_turns` from a named constant?
- [ ] Does code check the result of the run, and not the reply text?
