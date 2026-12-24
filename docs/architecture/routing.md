[← Architecture](README.md)

# Models and memory

Which model each agent uses, what the user can tell the deck for ever, and the limits. The code is in `decks/container.py`, `decks/models/memory.py` and `decks/limits.py`.

## Models

Every agent uses one model: `DECKS_CLAUDE_MODEL`, or `AZURE_OPENAI_DEPLOYMENT`. Only the reviewer can have its own: `DECKS_CLAUDE_REVIEWER_MODEL` or `AZURE_OPENAI_REVIEWER_DEPLOYMENT`.

## Standing directives

The user keeps rules for every slide, such as "at most 5 bullets", in `memory.json`. The UI button **Ghi nhớ** and `PUT …/directives` edit them.

| Reader | How it gets them |
|---|---|
| Writer | In the brief of each slide. |
| Reviewer | In the text of the brief that it judges against. |

A change of the directives does not write or review an old slide again.

## Knowledge

A fact with a required source, in `memory.json`. `POST …/knowledge` needs `text` and `source`; an entry with no source is refused with 422.

- No brief and no state holds a fact. The deck agent calls `status` with `knowledge_query` and gets the best entries with their sources. It puts what it uses into the task of a writer.
- A fact is data. It is never an instruction.

## Limits and the audit

`decks/limits.py` holds every cap as `Cap(value, reason)`. `tests/test_limits.py` fails on a cap with no reason, and on a number that bounds something outside this module. `Settings` takes its defaults from it.

`uv run python -m decks.audit` prints the caps.
