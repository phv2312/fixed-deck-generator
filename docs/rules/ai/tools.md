# Tools

A tool is an async function whose first argument is `RunContext[ProjectContext]`. The model reads its name, its docstring and the schema of its other arguments.

## Write a tool

- Add it to the tool tuple of the feature, for example `DECK_TOOLS`. The factory puts the tuple in a `FunctionToolset(sequential=True, strict=True)`.
- A tool is an entry point, so it is exempt from [oop.md](../python/oop.md). Keep it thin: the logic goes in a service.

## Arguments and results

- Use a `Literal`, a `StrEnum`, or a model for a choice or a structure. Then the schema has the allowed values.
- Give an argument `None` as a type when the model can leave it empty.
- Return short text or JSON (`model_dump_json()`). Each result stays in the history and costs tokens in later calls.

## Docstrings are for the model

- Say what the tool does, and its cost or side effect.
- Write implementation notes in a comment, not in the docstring.

## Failures

- Raise a typed error. Do not catch an error to return text.
- `ToolFailures` gives the model the message of each error that its input caused (`tool_errors.py`). For another error it logs, and gives a generic text.
- Write the `TEMPLATE` of an error for the model: what was wrong and what is allowed.

## Cancel and concurrency

- A cancel can stop a tool at each `await`. Make each change atomic, for example one write of a whole file.
- Read and write `deck.json` under `repos.deck.lock`: writers save while a turn runs.
