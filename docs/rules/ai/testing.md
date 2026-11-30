# Testing Agents

The rules of [testing.md](../python/testing.md) apply. This file adds the rules for agents.

The examples omit imports.

## No real model

- No test calls a real model. A real call is slow, costs money, and gives a different answer each time.
- Give a scripted model to the place that owns the model. See "One owner for the model" in [agents.md](./agents.md).
- Start from the `RunConfig` of the Container. Replace only the model and the tracing setting with `dataclasses.replace`. Then the test runs the real session limit and the real history filter.
- In version 0.25, `agents.testing.ScriptedModel` plays a list of steps. Build each step with `function_call` and `assistant_message`.

```python
async def test_turn_assigns_the_ticket(container: Container) -> None:
    """Test that a turn calls ``assign_ticket``, then streams the reply and ``done``."""
    model = ScriptedModel(
        [
            [function_call("assign_ticket", {"team": "billing"}, call_id="c1")],
            [assistant_message("Billing has the ticket.")],
        ]
    )
    config = replace(container.run_config, model=model, tracing_disabled=True)
    runner = make_runner(container, run_config=config)
    events = [event async for event in await runner.start("refund", make_context())]
    assert events[-1].type == "done"
    assert "Billing" in "".join(e.text for e in events if e.type == "token")
```

## What to test

| Part | Test |
|---|---|
| Service | Test it without the SDK. A tool only calls it. |
| Tool | Test through a scripted run that calls the tool. Assert the stored state, not the reply text. Assert that the output is JSON. |
| Tool failure function | Test each kind of error: a feature error, a validation error, an SDK error, and an unexpected error. |
| Run service | Test that a failed precondition raises before the stream. Test that a second `start` is rejected before the first stream is read. Test that each stream ends with `done`, also after an `error` event. |
| Cancel | Cancel the consumer from a cancel scope. Assert that the cleanup of the producer ran to its end and that the lock is free. Do not assert the cleanup of a tool: the SDK does not wait for it. |
| Event mapper | Give it SDK events that the test creates. Assert the application events. |
| History filter | Build a `CallModelData` with a list of items. Assert the items of the returned `ModelInputData`. |
| Session limit | Store a history in which the limit cuts a tool call from its output. Assert that the model input has no tool output without its call. |

## Checklist

- [ ] Does each test give a scripted model to the place that owns the model?
- [ ] Does each test start from the `RunConfig` of the Container, with tracing off?
- [ ] Is there a test for each part in the table that the change touches?
