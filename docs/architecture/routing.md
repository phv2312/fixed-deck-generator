[← Architecture](README.md)

# Routing, memory and evals

How the writers pick a model, what the user can tell the deck for ever, how a loop is found, and how a change is tested against a recorded session. The code is in `decks/agents/deck/services/`, `decks/models/memory.py`, `decks/limits.py` and `tests/evals/`.

## Routing

`Route.of(slide_type, deployments, escalations)` is a pure function. The type of a slide gives its difficulty, and the difficulty gives a deployment.

| Slide type | Difficulty | Why |
|---|---|---|
| `cover`, `closing` | easy | One idea, a fixed form. |
| `text`, `picture`, `table` | normal | |
| `chart`, `diagram` | hard | Boxes and connectors must match the figures. |

`SlideBrief.of` derives the type from the plan slide: first and last slide, then series, stages, rows, picture. Else it is `text`.

- `AZURE_OPENAI_DEPLOYMENT` is the normal deployment. `AZURE_OPENAI_EASY_DEPLOYMENT` and `AZURE_OPENAI_HARD_DEPLOYMENT` are optional. A level without its own deployment uses the normal one. When none is set, the reason says that the only deployment serves every level.
- A try with errors goes one level up, at most `ESCALATIONS` (2) times. The tries stay under `writer_max_attempts`. When the deployment changes, the new one gets the texts of the conversation, not the items of the first.
- The reason is in `SlideTask.route`, in `GET …/run` (`route`) and in the log event `writer_routed`.
- The reviewer has its own deployment. It is not routed.

## The decision model

`DecisionModel.decide(question, answers, text)` asks a small model for one word of a closed set. An error, a timeout and a word outside the set give `unknown`. It never raises.

Its caller: a writer that answers with words, not with a slide or a report. Code cannot tell a refusal from broken HTML. On `refusal`, the tries stop and the deck agent gets a `needs_orchestrator` report. On `broken` or `unknown`, the writer is asked again, as before. It uses the easy deployment.

## Standing directives

The user keeps rules for every slide, such as "at most 5 bullets", in `memory.json`. The UI button **Ghi nhớ** and `PUT …/directives` edit them.

| Reader | How it gets them |
|---|---|
| Deck agent | As the line `directives` of the deck state. So it gets them once, again when they change, and again in a new or cut session. A turn that failed leaves them in the history, so the next turn has them and they are not sent twice. |
| Writer | In the brief of each slide. Each write is a new conversation, so it always gets them once. The tries of one write keep them in the conversation. |
| Reviewer | In the text of the brief that it judges against. |

A change of the directives does not change old verdicts, which hash only the HTML and the theme.

## Knowledge

A fact with a required source, in `memory.json`. `POST …/knowledge` needs `text` and `source`; an entry with no source is refused with 422.

- No brief and no state holds a fact. The deck agent calls `status` with `knowledge_query` and gets the best entries with their sources. It puts what it uses into the `instruction` of a writer.
- The tool list of FR-11 does not change: `status` does the search.
- A fact is data. Nothing reads it to decide a hold, and an override comes only from `POST …/holds/{id}/override`.

## Loops and the replay eval

`CallTally` finds a loop (see [orchestration](orchestration.md#loops)).

`RecordingModel` writes each answer of the deck agent and of the writers to the file `DECKS_TAPE_FILE`, one JSON line each. The file holds the words of the user and the slides: keep it private. A session is a folder in `tests/evals/sessions/` with the approved `plan.json`, the `tape.jsonl` and a `baseline.json`.

`tests/evals/replay.py` plays the tape again: the tape is the only model. The deck agent, the jobs, the orchestrator and the writer are the real code. It sends each message of the user when the work before it is done, and it counts:

| Metric | Meaning |
|---|---|
| `wasted_actions` | Tool calls that failed, or repeated a call that worked. |
| `repeated_questions` | Questions that were asked before. |
| `wakes` | Turns of the deck agent without a message of the user. |

The test fails when a metric is above the baseline, or when the code makes more or fewer model calls than the tape has. It does not measure the effect of a prompt: the tape does not change when the prompt does. `pytest` runs it in CI.

To add a session: record one project at a time, with `DECKS_TAPE_FILE` from the approval of the plan on. While it records, one slide is written at a time and the reviewer is off, as in the replay. Discard a session in which a writer was asked again. Then copy the file and the plan, and write the baseline from a first replay.

## Limits and the audit

`decks/limits.py` holds every cap as `Cap(value, reason)`. `tests/test_limits.py` fails on a cap with no reason, and on a number that bounds something outside this module. `Settings` takes its defaults from it.

`uv run python -m decks.audit [--projects projects]` prints the caps, the holds and how often the user passed a hold, for each project.

## Limits against the requirements

| Requirement | What the code does | Why |
|---|---|---|
| FR-24: the reason is in an event | See [orchestration](orchestration.md#limits-against-the-requirements). | No event table. |
| FR-29: replay of every call | The reviewer, the decision model and the Chrome check are not replayed. A message of the user that came during a run is sent after the run. | They are not the tape of a model that steers the work, and a replay must not depend on Chrome or on timing. |
| FR-29: a session is recorded | The tape holds model answers. An answer of the user to a question is not in it. | The answers come through the API, not the model. |
| FR-30: overrides by code | The audit counts the overrides of each project, not for each hold code. | The log stores the id of a hold, which is a hash. |
