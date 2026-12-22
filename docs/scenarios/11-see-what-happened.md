[← Scenarios](./README.md)

# Scenario 11: see what the system did

Goal: for the operator of the server. Find which steps ran, how long they took, and which limits apply. No step here uses the model.

## Read the step log

1. Look at the terminal of the API after a chat turn.

2. Find the lines `agent_step`. Each line is one model call or one tool call:

   ```text
   agent_step  kind=model  agent=slide-reviewer  name=slide-reviewer  ms=4563  input_tokens=5120  output_tokens=210  error=None  trace_id=17e4...
   ```

3. Find the lines `writer_routed`. Each line says which model writes a slide, and why:

   ```text
   writer_routed  slide_id=p3  reason='closing slide is easy: deployment <name> (the only writer deployment, so every level uses it)'
   ```

The log has no text of your slides or messages.

## Run the audit

1. Run:

   ```bash
   uv run python -m decks.audit
   ```

2. Read the two parts: each cap with its reason, and each hold with its way forward.

## Run the replay test

1. Run:

   ```bash
   uv run pytest tests/evals -q
   ```

2. The test plays a recorded session again with the real code. The recording is the model, so no call goes out.

To record a new session, see [routing and evals](../architecture/routing.md).

## Check

- Each chat turn gives `agent_step` lines.
- The audit ends without an error.
- The replay tests pass. A failure means that the code now does more wasted work than the recorded session, or makes another number of model calls.
