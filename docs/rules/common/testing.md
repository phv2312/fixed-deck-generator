# Tests

This project keeps few tests. A person does not read generated unit tests, and writing and repairing them costs tokens.

This rule overrides each rule in `docs/rules/` that asks for a test.

## Rules

- Do not write a new test unless the user asks for it.
- When a test fails after a change, fix the code, or update the test if the behaviour changed on purpose.
- Do not add a test to show that a change works. Run the checks, and use the app.

## The two layers

| Folder | What it covers | When it runs |
|---|---|---|
| `tests/smoke/` | The app starts, one deck goes from chat to slides with a scripted model, the templates render, the layout check works. | `uv run pytest`, after each change and in CI. |
| `tests/live/` | The same flow with the real Claude, and one element edit. | `uv run pytest -m live`, only when the user asks. It uses the quota of the subscription. |

A smoke test never calls a real model.
