[← Scenarios](./README.md)

# Scenario 11: see what the system did

Goal: for the operator of the server. Find which steps ran, how long they took, and which limits apply. No step here uses the model.

## Read the step log

1. Look at the terminal of the API after a chat turn.

2. Find the lines `agent_step`. Each line is one model call or one tool call:

   ```text
   agent_step  kind=model  agent=slide-reviewer  name=slide-reviewer  ms=4563  input_tokens=5120  output_tokens=210  error=None  trace_id=17e4...
   ```

The log has no text of your slides or messages.

## Run the audit

1. Run:

   ```bash
   uv run python -m decks.audit
   ```

2. Read each cap with its reason.

## Check

- Each chat turn gives `agent_step` lines.
- The audit ends without an error.
