[← Architecture](README.md)

# Orchestration

The deck agent directs the writers. It does not write slides. Each writer is a sub-agent that works in the background and saves its slide. [Pydantic AI Harness](https://github.com/pydantic/pydantic-ai-harness) runs them: the app has no queue and no job store of its own.

## Who does what

| Role | Does | Does not |
|---|---|---|
| User | Asks, approves, adds wishes, stops. | |
| Deck agent | Starts, steers and stops writers. Adds plan slides, sets the theme, reads the deck. | Write or change slide HTML. |
| Writer | Writes one slide and saves it into `deck.json`. | Talk to the user. |

## Tools

| Tool | From | Job |
|---|---|---|
| `delegate_task` | Harness `SubAgents` | Start one writer for one slide. |
| `message_task` | Harness | Pass the words of the user to a writer that runs. |
| `cancel_task`, `check_task`, `list_tasks` | Harness | Stop or read a writer. |
| `add_plan_slides` | App | Add slides to the plan, before their writers start. |
| `set_theme` | App | Change the theme and check every slide. |
| `status` | App | The layout problems, or the HTML of one slide. |

## One write of the deck

```mermaid
sequenceDiagram
    participant U as User
    participant D as Deck agent
    participant W as Writers
    participant F as deck.json
    U->>D: write the deck
    D->>W: delegate_task, one for each slide
    D-->>U: the slides are being written (the turn ends)
    U->>D: add this to slide 4
    D->>W: message_task
    W->>F: save_slide
    U->>D: next message
    W-->>D: reports of the writers that ended
```

- `DelegationTasks` in the `Container` owns the writers. It stays open as long as the app, so a writer goes on after the turn that started it.
- A task that is not done after half a second goes to the background. Then the turn ends and the user can send the next message.
- Writer reports reach the deck agent with the **next message of the user**, in the same model call (`priority="asap"`). Nothing wakes the deck agent by itself.
- At most `DECKS_WRITER_CONCURRENCY` (4) writers call the model at once. The others wait in line (`max_concurrency` of the writer agent).
- Each writer counts its own model calls (at most `WRITER_TURNS`) and may run for `WRITER_SECONDS`.

## Phase

The phase is `generating` while writers run and the deck lacks a plan slide. Then it is `generated` with a deck, else `approved`. No file holds it: `WriterTasks.phase` derives it from the plan, the deck and the running writers.

## Stop and restart

- `POST …/run/cancel` stops the writers of one project, all at once. The saved slides stay. On Claude, the call can take about 10 seconds, because Claude Code is slow to close.
- The writers are in the memory of one process. A restart loses them. The phase needs no repair, because no file holds it.

## What the writers may overwrite

A writer saves over the slide with its id, also over a hand edit. The instructions tell the deck agent to write a written slide again only when the user asks, and to warn about hand edits. Code does not enforce it.

## Loops

`DetectLoops` of the harness stops the deck agent when it repeats the same tool call.
