[← Architecture](README.md)

# Agent layer

The agent layer turns a chat into a plan, and then a plan into a deck. The agents and their tools are types of the app. An [engine](#engines) built on Pydantic AI runs them on Claude or on Azure OpenAI. The code is in `decks/agents/`.

## How it works

A user starts with a rough idea. That is not enough to make good slides. Thus the **interview agent** first asks questions and writes a **plan**: the audience, the theme, and one outline for each slide.

The user reads the plan and approves it. This is the point of control: no deck is built from a plan without approval.

Then the user asks for the deck, and the **deck agent** takes over. It reads the same chat history, so the user does not repeat anything. It directs the writers ([orchestration](orchestration.md)). A **slide writer** writes the HTML of each slide, and a **slide reviewer** judges it. See [review](review.md). See [deck generation](deck-generation.md).

Later, the user can want to change only one table or one text. A chat turn is too much for that. A small **element editor** changes only that element, outside the chat.

## Overview

### From chat to deck

`ProjectRunner` receives each chat message and selects the agent from the [phase](#phases) of the project.

```mermaid
flowchart LR
    Runner[ProjectRunner] --> Interview[Interview agent]
    Runner --> Deck[Deck agent]
    Interview -->|writes| Plan[(plan.json)]
    Plan -->|read by| Deck
    Deck -->|spawn_writer, steer, close| Jobs[DeckJobs]
    Jobs -->|reports| Deck
    Jobs --> Gen[DeckGenerator]
    Deck -->|set_theme, status| Gen
    Gen --> Writer[SlideWriter]
    Writer -.-> Reviewer[SlideReviewer]
    Gen -->|writes| Built[(deck.json)]
```

### Changes outside the chat

The user can also change a built deck directly.

```mermaid
flowchart LR
    API[HTTP API] -->|save a slide| Built[(deck.json)]
    API -->|AI edit of an element| Element[ElementAiEditor]
    API -->|add, copy, remove, move| Ops[SlideOps]
    API -->|add a slide with AI| Writer[SlideWriter]
    Writer --> Ops
    Element -.->|new HTML to the client| API
    Ops --> Built
    Ops --> Plan[(plan.json)]
```

## One chat turn

```mermaid
sequenceDiagram
    participant C as Client
    participant A as HTTP API
    participant R as ProjectRunner
    participant G as Agent
    C->>A: message
    A->>A: lock the project
    A->>R: start the turn
    R->>G: run the agent of the phase
    loop while the agent works
        G-->>R: text, tool calls, progress
        R-->>A: events
        A-->>C: events
    end
    R-->>A: Done
    A-->>C: Done
    A->>A: unlock the project
```

If the turn fails, the client gets an error event, and then `Done`.

## Phases

| Phase | Meaning | Agent of a chat turn | Next step |
|---|---|---|---|
| `draft` | New project. | Interview | The plan changes. |
| `interviewing` | The plan still misses something. | Interview | The plan is complete: `review`. |
| `review` | The plan is complete. | Interview | The user approves: `approved`. |
| `approved` | The user approved the plan. | Deck | The user asks for the deck. |
| `generating` | A background run writes every slide. | Deck | Success: `generated`. Failure or cancel: `generated` with a deck, else `approved`. |
| `generated` | The deck is ready. | Deck | The deck agent repairs or edits it. |

The phase is not one field that each step writes. Until the build starts, the caller derives it with `Plan.phase(stored)`, where `stored` comes from `ProjectRepository.phase()`: `draft` before the first edit, then `interviewing` or `review` by what is missing, and `approved` when the plan is approved. Only the build writes a phase, `generating` or `generated`, to `state.json`. A plan edit does not touch the state, so the plan has no dependency on it.

The user approves with a button of the client, not with a chat message. The API call is `POST …/plan/approve`.

After the approval, the deck agent has no plan tool. It directs the writers: it can generate the deck, rewrite slides, add new slides, change the theme, read the state and ask the user. In `generated`, the user can still add a blank slide, copy a slide, remove a slide, or move a slide. `SlideOps` does this without a model. It changes the plan and the deck, and the plan stays approved. A new slide that the user asks AI to write uses the `SlideWriter`. Before the deck agent adds slides, it asks the user in the chat for what is missing and shows the new slides. A chat message is enough here because the phase and the approval do not change. A run that is cancelled removes the new plan slides that the deck does not have.

## Where to look

| Part | Job | Code in `decks/` |
|---|---|---|
| `ProjectRunner` | Runs one chat turn and streams its events. | `agents/runner.py` |
| Interview agent | Asks questions and edits the plan. | `agents/interview/` |
| Deck agent | Directs the writers. Tools: `spawn_writer`, `steer`, `set_theme`, `status`, `ask_user`, `close`. | `agents/deck/` |
| `DeckJobs`, `Orchestrator` | Run the writers in the background, and wake the deck agent for their reports. | `jobs/` |
| `DeckGenerator`, `SlideWriter`, `SlideReviewer` | Write and review the slides. | `agents/deck/services/` |
| `DeckChecks` | Checks the slides of a deck and changes its theme. | `agents/deck/services/deck_checks.py` |
| `SlideOps` | Adds, copies, removes and moves slides. | `agents/deck/services/slide_ops.py` |
| `ElementAiEditor` | Changes one element with an instruction. | `agents/element/` |
| Picture description | Writes the `alt` of an upload. | `agents/upload/` |
| Slide package | Measures and renders slide HTML. | `slides/` |
| Stream events | The contract with the client. | `agents/models.py` |
| Repositories | Read and write the project files. | `repos/` |
| `Container` | Creates the clients, agents, and repositories. | `container.py` |

## Project files

One folder holds one project.

| File | Content |
|---|---|
| `project.json` | Name and creation time. |
| `state.json` | The phase of a build (`generating`, `generated`). |
| `plan.json` | The plan. |
| `deck.json` | The theme, the revision (a number that grows with each change), and the id and HTML of each slide. |
| `chat.json` | The full chat history. A turn loads only the newest part. |
| `usage.json` | The tokens that the project used, and its budget. |
| `memory.json` | The standing directives and the knowledge. |
| `assets/` | Uploads of the user (`u<n>`). |

## Engines

`DECKS_AGENT_BACKEND` selects the model service: `claude` (default), with a Claude subscription, or `openai`, with Azure OpenAI. The `Container` builds the engines. The services and the runner get an engine and do not know which one it is. The code is in `agents/engine/`.

An agent is an `AgentSpec`, and a tool is a `Tool` with a pydantic model of its arguments. `PydanticEngine` runs both kinds of work, for both model services. Only `agents/engine/` imports Pydantic AI.

| Work | Call |
|---|---|
| One answer of an agent without tools: a writer, the reviewer, the element editor, a description or the decision model. | `Engine.ask` |
| A chat turn with tools, which gives its events. | `Engine.stream` |

`PydanticEngine` raises `ModelRunError` for a permanent failure and `ModelUnavailableError` for one that can pass. A missing Claude CLI is permanent.

Pydantic AI keeps a Claude prompt cached for five minutes after its last use. When the cache of a writer model is cold, `SlideWriter` lets one slide run first, so that the others read the cache and do not each write it (`PromptCacheWarmup`). Azure decides what it caches, and no call waits.

In a chat turn:

- A tool raises the errors of the app. The engine gives their text to the model, which can then correct the call. The model gets only a generic text for another error.
- The tools of one answer run one after the other, so two edits of the plan do not lose one change.
- A tool in `AgentSpec.stop_at` ends the turn, but only when it worked. The interview agent stops after `ask_user_question`.
- `chat.json` gets the message first, then each answer and each tool call with its output. A cancelled turn leaves no call without its output. A tool that a cancel stops still gets an output, which says that its change may be saved.
- A turn loads the newest `DECKS_HISTORY_LIMIT` items, and shortens the tool outputs of earlier turns. A chat that an older version wrote opens as it is.
- On Claude, a tool output is cut at 45,000 characters.
- A turn without a message and without a deck note does not call the model.

With `DECKS_TAPE_FILE`, on both backends, `RecordingEngine` writes each answer of a chat turn and of the writers to a tape, which the replay test reads.

## Token budget

Each project has a budget of tokens. It counts the output, and the input that the model did not read from its cache. The default is `DECKS_TOKEN_BUDGET` (512,000), and the API can change it for one project. `ProjectUsage` in `usage.json` holds the budget and the tokens used. `cached_input` is a part of the input that the model read from its cache. It is shown, and it does not count against the budget, the run cap or the task cap.

| Work | Where the tokens are counted | When they are stored |
|---|---|---|
| A chat turn | `ProjectRunner`, from the usage that the engine reports. | At the end of the turn, also when it failed or the client left. |
| A turn that the orchestrator starts | As a chat turn. | At the end of the turn. |
| A writer of a run | One `UsageMeter` for each slide. The writer and the reviewer add their usage to it. | After each slide. |
| An AI edit of an element, and a slide that AI adds | `DeckService`, with a `UsageMeter`. | At the end of the edit, also when it failed. |
| The description of an upload | `UploadService`, with a `UsageMeter`. | At the end of the upload. |

The check is hard. A project at its budget gets 409 `TokenBudgetExceededError` before a chat turn and before an AI edit. Inside a turn, `ProjectContext.ensure_budget` counts the stored tokens, the tokens of the finished runs of this turn, and the main run so far. `spawn_writer` calls it, and the writer and the reviewer call it again before each model call. The error then goes to the model as a tool failure, so the turn itself goes on: the model can still answer, but it cannot build. An upload still works, with the file name as `alt`.

The background runs of all projects are in one SQLite file, `runs.db`, next to the project folders. See [orchestration](orchestration.md#store).

A background run stores the tokens of each slide while a turn can run, so `UsageRepository` has its own lock for each project. A turn that used tokens sends a `usage` event before `done`.

## Traces

The engine writes one `agent_step` log line for each model call and each tool call: the time, the error, the name of the agent or tool, and the tokens of a model call. The lines of one run have the same `trace_id`. One answer of an agent without tools has one line for all its model calls. No content is logged, and no trace leaves the process.

## Uploaded pictures

A user uploads a picture and mentions it in a message, for example `@u1`. The instructions of the interview agent and the deck agent list each upload: its id, path, size, and description. The agent cannot see the picture itself.

The interview agent can set the picture of a plan slide (`content.image`). The writer gets the list of the pictures of the project. A slide shows a picture as `<img src="assets/u1.png">`. `SlideBrief.picture_issues` reports an error when a slide must show a picture and does not.

A rebuild writes the slides of the deck again, but it leaves each slide that the user edited by hand (`Slide.edited`, see [orchestration](orchestration.md#what-the-writers-must-not-undo)). The code enforces this. The prompt also tells the agent to ask the user before a rebuild.

The description of a picture comes from a model that read an untrusted file. Thus it is one short line, and the prompt says that it is data.

## Edit one element with AI

This is not a chat turn. It has no chat history and no phase. The client sends the `outer_html` of the selected element, an instruction, and the slide for context.

`ElementAiEditor` asks the model for the new element. It makes at most two tries. The result must be one HTML element. The server does not change the deck: it returns the new fragment, and the client puts it in the DOM and saves the slide.

| Guarantee | How |
|---|---|
| The agent cannot reach another element. | It gets only one element, and it has no tools. |
| A failed edit leaves no trace in the deck. | The server never writes the deck for it. |

## Rules that must stay true

| Rule | Reason |
|---|---|
| Only the start of the app creates the `Container`. | One owner closes the clients. |
| Set the model only in the `Container`, not in an agent. | An agent that a tool starts then uses the same model. |
| Lock the project before you call `ProjectRunner`. The runner does not lock. Over HTTP, `lock_project` does it. | Two turns must not write at the same time. |
| A stream always ends with `Done`. An error is an event. | The client has one way to finish. |
| Change `deck.json` only with `DeckRepository.commit`. | Each change gets the next revision number. |
| `SlideOps` changes the plan and the deck together. If a step fails, it restores both. | The two must not disagree. |

## Read more

- [Deck generation](deck-generation.md)
- [Orchestration](orchestration.md)
- [Slide HTML](slide-html.md)
- [HTTP API](http-api.md)
- [AI rules](../rules/ai/README.md): tools, context, streams, and sessions.
- [Template rules](../rules/python/templates.md): prompts.
