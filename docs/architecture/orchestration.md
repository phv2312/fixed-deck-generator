[← Architecture](README.md)

# Orchestration

The deck agent directs the writers. It does not write slides. The writers work in the background, and they report back to it. The code is in `decks/jobs/` and `decks/agents/deck/`.

## Who does what

| Role | Does | Does not |
|---|---|---|
| User | Asks, approves, answers, steers, cancels. | |
| Deck agent (orchestrator) | Starts, steers and closes writers. Sets the theme. Asks the user. | Write or change slide HTML. |
| Writer | Writes one slide, or reports why it cannot. | Change `deck.json`. |
| `DeckJobs` | Runs the writers, merges their slides, watches them. It is what the rest of the app calls. | Call the model itself. |

The deck agent has these tools and no other: `spawn_writer`, `steer`, `set_theme`, `status`, `ask_user`, `close`.

The code of the jobs is in `decks/jobs/`. Each class has one job:

| Class | Job |
|---|---|
| `DeckJobs` | What the app calls: spawn, steer, close, cancel, ask, state, reports. |
| `OrderCheck` | Refuses an order that cannot work, or that would undo the work of the user. |
| `CommandRunner` | Applies `spawn`, `steer`, `close` and `cancel` from the inbox. |
| `WorkerPool` | One `RunWorker` for each project, and the ticker that finds silent writers. |
| `RunWorker` | Starts a writer for each ready slide. |
| `SlideAttempt` | Writes one slide, and holds it when that fails. |
| `TaskOutcomes` | Records a held slide, and tells the orchestrator or the user. |
| `DeckMerge` | Puts the slides of a run into the deck. |

To add a command: a kind in `Command`, a handler in `CommandRunner` and a method in `DeckJobs`.

## Work and results

Each command and each report is a row of the inbox (`messages` in `runs.db`) before anything acts on it. A reader acks a message after it handled it, so a message can come two times. The key of a message drops a second copy, and a run keeps the keys of the commands that it took.

```mermaid
sequenceDiagram
    participant A as Deck agent
    participant J as DeckJobs
    participant W as Writers
    participant O as Orchestrator
    A->>J: spawn_writer (stored, then done)
    A-->>A: the turn ends
    J->>W: one task for each slide
    W-->>J: slide, or a report
    J->>J: merge into deck.json
    J->>O: reports wait in the inbox
    O->>A: a turn without a user message
    A->>J: spawn_writer, ask_user or close
```

## Runs and tasks

A **run** holds one task for each slide that it writes. A task is `queued`, `writing`, `reviewing`, `done` or `held`. A project has one running run. A command that comes during the run adds tasks to it, or queues tasks again. A new run keeps the held tasks of the last one, so that a retry still finds them.

A full run writes every slide, and the project is in the phase `generating`. A run that writes some slides leaves the phase as it is, so the user can go on with the editor. Each slide that is written is stored with the run. After a restart, the run writes only the missing slides.

A run merges its slides into the deck at its end, under the project lock:

- A slide that the user changed during the run stays, and a question tells the user.
- A deleted slide stays deleted. The order follows the plan.
- When the theme changed during the run, every slide is checked in the new theme.

### Whose turn it is

`Run.turn` reads the ordered rule table `TURN_RULES`. The first rule that matches wins, and the task records its name.

| Rule | Matches | Turn of |
|---|---|---|
| `asks-the-user` | Held with a question. | user |
| `held` | Held. | deck agent |
| `written` | The slide is made. | nobody |
| `blocked` | It waits for a slide that is not settled. | the other slide |
| `ready` | All other tasks. | writer |

### Task graph

A task can wait for other slides (`blocked_by`). A link that makes a cycle is refused. In a full run, the closing slide waits for the content slides. A writer can also ask to wait. The brief of a task that waited has the takeaway of each of those slides.

### Reports

A report has a status: `finished`, `needs_human`, `waiting_for`, `failed` or `needs_orchestrator`. A writer can answer with a report as JSON in place of a slide. A JSON reply that does not fit the schema is an error of that try, and the task does not change. All other reports come from the code: errors that remain give `needs_orchestrator`, and a failure gives `failed`.

A task that cannot go on is **held**. A slide that the deck does not have gets a plain slide. A slide that the deck has stays. A full run replaces it, unless the user edited it.

| Hold | Cause |
|---|---|
| `provider` | The model service failed for `DECKS_PROVIDER_RETRY_SECONDS`. |
| `budget` | The project, the run or the slide used its tokens. The user gets a question. |
| `crashed` | The process stopped three times while it wrote the slide. |
| `report` | The writer reported `failed`, `needs_orchestrator` or a wait that cannot work. |
| `question` | Only the user can decide. |
| `stalled` | The writer went silent two times. |
| `error` | Any other failure. The server log has it. |

When the same errors stay three times in a row, the user gets a question and the deck agent is not asked again.

### Silent writers

A writer sends a heartbeat before and after each model call and render. One ticker reads them with an injected clock. A writer that is silent for 2 minutes is cancelled. The first time, it starts again. The second time, the deck agent gets a report. The third time, the user gets a question.

## What the writers must not undo

- A cancel stops the writers, and drops the reports, the words for writers and the questions that wait. After it, only a message of the user starts writers again.
- A turn without a user message cannot draw every slide of an existing deck again.
- A slide that the user edited by hand is written again only when the user asks, and the order names it and says what to change. An order that names every slide is a rebuild and leaves it too. An answer in the question panel is not such a request. `steer` that names no slide, or every slide of the run, leaves a slide that the user edited by hand, and says so.
- A change that is asked after a hand edit starts from the edited slide.
- While a full run goes on, a second full order is refused. `steer` passes the words on.
- A command that fails is dropped, so that it cannot block the next one. The deck agent gets a report when the failure was not expected.

## Steering and questions

- `steer` passes on the words of the user as they are. They wait in the inbox of each slide. A running writer does not get them during its call: the slide is written once more. With `restart`, the call stops at once.
- The brief of a slide has the request for the deck and each later message for that slide, word for word.
- `ask_user`, a writer report, an `ask` finding of the [reviewer](review.md) and a budget stop store a question. The questions of a slide close when the slide is written again or closed. `GET …/questions` lists them. `POST …/questions/{id}/answer` gives the answer to the next writer of the slide and to the deck agent.

## The orchestrator turn

The reports wake the deck agent for a turn without a user message: when the run ends, or at once for a silent writer and for an answer of the user. A report that comes while writers run waits until then. The turn takes the project lock, as a chat turn does. The deck agent wakes at most `MAX_WAKES` (3) times on its own. A message or an answer of the user resets the count. A failed turn keeps the reports.

## What the deck agent reads

Each turn of the deck agent starts with a developer message with the state of the deck: one line for the deck and one for each slide, then the new reports. The first message has all lines. A later one has only the lines that changed. `DeckState` reads what the model saw from the history. When the full state is no longer in the loaded history, it is sent again.

## Store

`runs.db` in the projects folder holds the runs, the inbox, the questions, the wake count and the [programs](programs.md). A cancel of a run keeps the questions of a program. This differs from two [backend rules](../rules/backend/README.md): the store uses `sqlite3` of the standard library, not SQLAlchemy and Alembic, and the jobs do not use Temporal. The app is one process.

## Loops

`CallTally` counts the tool calls of the deck agent since the user last spoke. The same call (same name and same arguments) that fails 3 times, or works 10 times, is one report in the inbox of the orchestrator, and it wakes the deck agent. The report comes once for each loop. See [routing](routing.md#loops-and-the-replay-eval).

## Limits against the requirements

| Requirement | What the code does | Why |
|---|---|---|
| FR-4: every result is a message | A written slide is stored in its run. Only a report that needs the deck agent is a message. `set_theme` and a retry act at once. | The run is already durable, and they can be done again with no harm. |
| FR-8: reserve tokens for parallel writers | Before each call, the tokens of all writers in flight are counted. A call can go over a cap by its own size. | The size of a call is not known before it. |
| FR-16: a task has `blocks` | The edge is on the task that waits (`blocked_by`). | It is the same edge, and the turn rule reads it there. |
| FR-17: apply at the next try | The words apply at the next write of the slide, after the tries of this one. | One write is short, and the writer stays simple. |
| Section 6: an event for each state change | A task keeps its rule, its reason and its route. There is no event table. | No reader needs one yet. |
| FR-24: the reason is in the event | The reason is in the task (`route`), in `GET …/run` and in the log event `writer_routed`. | The same: no event table. |
| FR-11: the six tools | The tools stay the six. `status` also searches the knowledge. The user starts a [program](programs.md), not the deck agent. | A new tool would break FR-11, and a search has the same reader as `status`. |

## Settings

Every cap has its value and its reason in `decks/limits.py`.

| Variable | Default | Meaning |
|---|---|---|
| `DECKS_RUN_TOKEN_BUDGET` | 512,000 | Tokens of one run. |
| `DECKS_TASK_TOKEN_BUDGET` | 150,000 | Tokens of one slide in a run. |
| `DECKS_PROVIDER_RETRY_SECONDS` | 1800 | Wait for a failing model service. |
