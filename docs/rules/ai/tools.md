# Tools

A tool is a function that the model can call. The model reads its name, its docstring, and its parameter schema. The result goes back to the model, and the session stores it.

The examples omit imports.

## A tool is an entry point

- A tool is a framework callback. It is exempt from [oop.md](../python/oop.md), like a CLI command.
- Keep a tool thin. Build the service with `Service.from_context(ctx.context)` and call one service method. Put the logic in the service. See [context.md](./context.md).
- A tool that changes state tells the client through the event sink, when the client must know. See [streaming.md](./streaming.md).

```python
@function_tool(failure_error_function=tool_error)
async def send_reply(ctx: RunContextWrapper[TicketContext], text: str) -> str:
    """Send the reply to the customer. It sends an email."""
    reply = await ReplyService.from_context(ctx.context).send(text)
    return reply.model_dump_json()
```

## Parameters and results

- Type each parameter. Use a `StrEnum`, a `Literal`, or a pydantic model for a choice or a structure. Then the SDK puts the allowed values in the schema.
- Follow the rules for keyword-only parameters in [coding-style.md](../python/coding-style.md).
- The service returns a pydantic model. The tool returns its JSON with `model_dump_json()` and is annotated `-> str`.
- Do not return the model itself. The SDK sends `str(value)` for a value that is not one of its own output types (version 0.25). For a pydantic model, that is `a=1 b='x'`. For a `dict`, that is the Python repr. Neither is JSON.
- Keep a result small. Return ids, counts, and short views. Do not return a whole document. Each result goes into the history and costs context in each later call.

## Docstrings are for the model

The SDK sends the docstring to the model as the description of the tool. The `Args` section gives the description of each parameter.

- Write the first line for the model: what the tool does.
- Also state the cost or the side effect, for example "It sends an email."
- Do not write implementation notes in the docstring. Write them in a comment.

## Tool failures

Each tool sets `failure_error_function` to one shared function of the feature. The SDK calls it when the tool raises. The SDK also calls it when the arguments of the model are not valid. The return value goes to the model as the result of the call. Then the model can correct the call.

Return the message of each error that comes from the input of the model:

- A feature error. Write its `TEMPLATE` for the model: say what was wrong and what is allowed.
- A domain model error, and a `ValidationError` of a model that the tool builds from its arguments. For a `ValidationError`, return the message of each item. Do not return the input values.
- The SDK error for arguments that are not valid (`ModelBehaviorError`). In version 0.25 its message only names the tool by default. The setting `OPENAI_AGENTS_DONT_LOG_TOOL_DATA` hides the detail.

For any other error, log it and return a generic text. Its message can contain a path, a URL, or a secret. The failure function is the boundary that handles the error. See [logging.md](../python/logging.md).

- In the tool, raise a typed error. Do not catch an error to return text.
- The failure function is a framework callback. It is exempt from [oop.md](../python/oop.md).

```python
GENERIC_TOOL_ERROR = "The tool failed because of an internal error."


def tool_error(ctx: RunContextWrapper[Any], error: Exception) -> str:
    """Tell the model why a tool call failed, so that it can correct the call."""
    if isinstance(error, SupportError | ModelError | ModelBehaviorError):
        return str(error)
    if isinstance(error, ValidationError):
        items = error.errors(include_input=False, include_url=False)
        return "; ".join(item["msg"] for item in items)
    logger.error("tool_failed", error_type=type(error).__name__, exc_info=error)
    return GENERIC_TOOL_ERROR
```

## Budgets

A tool can be expensive, for example when it calls another model or an external service. You can then limit its use. Return the remaining budget in the result. Raise a feature error when the budget is empty.

- A budget for one run is a field of the context. The tool calls a method of the context that counts the use and raises. See "State of one run" in [context.md](./context.md).
- A budget for all runs of one project is stored state. Keep it in a repository.
- A call that fails still counts, because the model call has a cost.

## Checklist

- [ ] Does each tool build its service with `from_context` and call one method?
- [ ] Does each tool set `failure_error_function` to the shared function?
- [ ] Does each tool return small JSON text, not a model object?
- [ ] Does the model get the message of each error that its input caused?
- [ ] Does the failure function log and hide each other error?
- [ ] Does each docstring tell the model what the tool does and what it costs?
