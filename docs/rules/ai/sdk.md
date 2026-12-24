# Use the OpenAI Agents SDK

This file shows how the parts of `openai-agents` fit together. Read it before your first agent. Each part has its own rule file for the details.

The examples use a support desk. They omit imports.

## The parts

| Part | SDK name | Where it lives | Rule |
|---|---|---|---|
| Agent | `Agent[ContextT]` | `factories.py` | [agents.md](./agents.md) |
| Run | `Runner.run`, `RunConfig` | `runner.py` | [agents.md](./agents.md) |
| Tool | `@function_tool` | `tools.py` | [tools.md](./tools.md) |
| State of a run | `RunContextWrapper[ContextT]` | `context.py` | [context.md](./context.md) |
| Prompt | `instructions` | `templates/` | [templates.md](../python/templates.md) |

One run goes like this: the run service creates a context and calls `Runner.run`. The model calls tools. The tools write their results in the context. The run service reads the result from the context, not from the reply text.

## The model

Create one client, one model, and one `RunConfig` in the Container. For Azure OpenAI, give an `AsyncAzureOpenAI` client to the model. Close the client when the Container closes.

```python
class Container:
    @cached_property
    def run_config(self) -> RunConfig:
        model = OpenAIResponsesModel(
            model=self._settings.azure.deployment, openai_client=self.openai_client
        )
        return RunConfig(model=model, tracing_disabled=True)
```

The SDK sends traces to OpenAI by default. Set `tracing_disabled` when the app must not do this, for example when it uses an Azure key only.

## A run that must use tools

Use these settings when the result of a run is what a tool saved, not a text reply.

- `tool_choice="required"`: the model must call a tool.
- `reset_tool_choice=False`: keep that choice after the first tool call. By default, the SDK resets it, and a text reply can then end the run with nothing saved.
- `parallel_tool_calls=False`: use it when a tool needs the result of the tool before it.
- `tool_use_behavior`: end the run only when the save succeeded.

```python
def stop_when_saved(
    ctx: RunContextWrapper[Any], results: list[FunctionToolResult]
) -> ToolsToFinalOutputResult:
    saved = ctx.context.saved
    return ToolsToFinalOutputResult(is_final_output=saved, final_output="saved" if saved else None)


def build_reply_agent() -> Agent[ReplyContext]:
    return Agent[ReplyContext](
        name="reply",
        instructions=ReplyPrompts().write_for,
        tools=list(REPLY_TOOLS),
        model_settings=ModelSettings(tool_choice="required", parallel_tool_calls=False),
        tool_use_behavior=stop_when_saved,
        reset_tool_choice=False,
    )
```

## A tool that shows a picture

A tool can return text and images. The model then sees the picture and can correct its own work. Return a list of `ToolOutputText` and `ToolOutputImage`. Give the image as a data URL. Keep the picture small, because it costs tokens in each later call.

```python
@function_tool(failure_error_function=tool_error)
async def view_page(ctx: RunContextWrapper[ReplyContext]) -> list[ToolOutputText | ToolOutputImage]:
    """Look at the page as the customer sees it."""
    png = await ctx.context.browser.screenshot()
    url = "data:image/png;base64," + base64.b64encode(png).decode("ascii")
    return [ToolOutputText(text="the page:"), ToolOutputImage(image_url=url)]
```

## Calls, cost, and limits

Count the model calls with `RunHooks`. `on_llm_start` runs before each call, so it can stop a run that reaches the limit. `on_llm_end` gets the token usage.

```python
class Meter(RunHooks[Any]):
    def __init__(self, budget: CallBudget) -> None:
        self._budget = budget

    async def on_llm_start(
        self,
        context: RunContextWrapper[Any],
        agent: Agent[Any],
        system_prompt: str | None,
        input_items: list[TResponseInputItem],
    ) -> None:
        self._budget.count_call()

    async def on_llm_end(
        self, context: RunContextWrapper[Any], agent: Agent[Any], response: ModelResponse
    ) -> None:
        self._budget.record(response.usage.input_tokens, response.usage.output_tokens)
```

- Set both limits: `max_turns` for one run, and a call limit for one unit of work.
- Limit the runs that go at the same time with an `asyncio.Semaphore`.
- Know the scope of each counter. When one object keeps usage for one unit of work, create a new one for the next unit. Otherwise the records repeat and the limit is shared.
- Record the usage of a failed run too, because it has a cost.

## Errors

The SDK wraps an error that leaves a tool. To give the caller your own error, raise the cause.

```python
class SupportRunner:
    async def run(self, ctx: TicketContext, message: str) -> None:
        try:
            await Runner.run(self._agent, message, context=ctx, max_turns=MAX_TURNS)
        except (AgentsException, OpenAIError) as error:
            if isinstance(error.__cause__, AppError):
                raise error.__cause__ from None
            raise ModelRunFailedError(str(error)) from error
```

A run that stops at `max_turns` can still have a usable result in the context. Read the context before you decide that the run failed.

## Checklist

- [ ] Does the Container create the client, the model, and the `RunConfig` one time?
- [ ] When a tool must save the result, are the four tool settings right?
- [ ] Does each unit of work have a call limit and its own usage records?
- [ ] Does the run service read the result from the context?
