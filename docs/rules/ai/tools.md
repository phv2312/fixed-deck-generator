# Tools

A tool is a `Tool`: a name, a description, a pydantic model of the arguments, and an async function. The model reads the first three.

## Write a tool

- Write the arguments as a pydantic model, `<Name>Args`.
- Write the function as `async def name(call: ToolInvocation[ProjectContext], args: <Name>Args) -> str`.
- Build it with `Tool[ProjectContext].of(<Name>Args, name)`. The name and the docstring of the function become the name and the description of the tool.
- Add it to the tool tuple of the feature, for example `DECK_TOOLS`.
- A tool is an entry point, so it is exempt from [oop.md](../python/oop.md). Keep it thin: the logic goes in a service.

## Arguments and results

- Use a `Literal`, a `StrEnum`, or a model for a choice or a structure. Then the schema has the allowed values.
- The engine makes each field required in the schema. Give a field `None` as a type when the model can leave it empty.
- Return short text or JSON (`model_dump_json()`). Each result stays in the history and costs tokens in later calls.

## Docstrings are for the model

- Say what the tool does, and its cost or side effect.
- Write implementation notes in a comment, not in the docstring.

## Failures

- Raise a typed error. Do not catch an error to return text.
- `failure_text` in `tool_errors.py` gives the model the message of each error that its input caused. For another error it logs, and gives a generic text.
- Write the `TEMPLATE` of an error for the model: what was wrong and what is allowed.

## Cancel and concurrency

- A cancel can stop a tool at each `await`. Make each change atomic, for example one write of a whole file.
- The engine runs the tools of one answer one after the other.
