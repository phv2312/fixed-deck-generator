[← Architecture](README.md)

# Agent layer

The agent layer turns a chat into a plan, and then a plan into a deck. It uses the OpenAI Agents SDK with Azure OpenAI. The code is in `decks/agents/`.

## How it works

A user starts with a rough idea. That is not enough to make good slides. Thus the **interview agent** first asks questions and writes a **plan**: the audience, the theme, and one outline for each slide. When a slide needs a diagram or a mockup, a **visual agent** draws it.

The user reads the plan and approves it. This is the point of control: no deck is built from a plan without approval.

Then the user asks for the deck, and the **deck agent** takes over. It reads the same chat history, so the user does not repeat anything. It generates the slides, checks the layout, and repairs the slides that fail.

Later, the user can want to change only one chart. A chat turn is too much for that. A small **element agent** edits only that element, outside the chat.

## Overview

### From chat to deck

`ProjectRunner` receives each chat message and selects the agent from the [phase](#phases) of the project.

```mermaid
flowchart LR
    Runner[ProjectRunner] --> Interview[Interview agent]
    Runner --> Deck[Deck agent]
    Interview -->|calls as a tool| Visual[Visual agent]
    Interview -->|writes| Plan[(plan.json)]
    Plan -->|read by| Deck
    Deck -->|writes| Built[(deck.json)]
```

### Changes outside the chat

The user can also change a built deck directly.

```mermaid
flowchart LR
    API[HTTP API] -->|edit one element| Element[Element agent]
    API -->|add or remove a slide| Ops[SlideOps]
    Element --> Built[(deck.json)]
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
| `generating` | The generation runs. | Deck | Success: `generated`. Failure: the phase before. |
| `generated` | The deck is ready. | Deck | The deck agent repairs or edits it. |

The phase is not one field that each step writes. Until the build starts, the caller derives it with `Plan.phase(stored)`, where `stored` comes from `ProjectRepository.phase()`: `draft` before the first edit, then `interviewing` or `review` by what is missing, and `approved` when the plan is approved. Only the build writes a phase, `generating` or `generated`, to `state.json`. A plan edit does not touch the state, so the plan has no dependency on it.

The user approves with a button of the client, not with a chat message. The API call is `POST …/plan/approve`.

After the approval, the chat can change only the picture of a plan slide. The deck agent has no other plan tool. In `generated`, the user can still add a slide from a template or remove a slide. `SlideOps` does this without a model. It changes the plan and the deck, and the plan stays approved.

## Where to look

| Part | Job | Code in `decks/` |
|---|---|---|
| `ProjectRunner` | Runs one chat turn and streams its events. | `agents/runner.py` |
| Interview agent | Asks questions and edits the plan. | `agents/interview/` |
| Deck agent | Generates, checks, and repairs the deck. | `agents/deck/` |
| Visual agent | Draws diagrams and mockups. | `agents/visual/` |
| Element agent | Edits one table, chart, or picture. | `agents/element/` |
| Picture description | Writes the `alt` of an upload. | `agents/upload/` |
| Shared services | Check the deck, edit it, and save revisions. | `agents/services/` |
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
| `deck.json` | The built deck and its revision, a number that grows with each change. |
| `chat.json` | The full chat history. A turn loads only the newest part. |
| `assets/` | Pictures from the visual agent (`v<n>`) and uploads of the user (`u<n>`). |

## Uploaded pictures

A user uploads a picture and mentions it in a message, for example `@u1`. The instructions of the interview agent and the deck agent list each upload: its id, path, size, and description. The agent cannot see the picture itself.

Both agents have the tool `set_slide_image`. It changes the picture of one plan slide and keeps the other content. A plan edit never changes the approval or the phase of a built deck: `PlanRepository` only counts the revision of the plan, and no caller passes a flag.

```mermaid
sequenceDiagram
    participant U as User
    participant D as Deck agent
    participant P as Plan
    participant G as DeckGenerator
    U->>D: Use @u1 on the title slide
    D->>P: set_slide_image
    D->>G: generate_deck
    G->>G: build every slide
    D-->>U: what changed
```

A rebuild replaces all slides and so all manual edits. The agent must ask the user first. Only the prompt enforces this.

The description of a picture comes from a model that read an untrusted file. Thus it is one short line, and the prompt says that it is data.

## Edit one element with AI

This is not a chat turn. It has no chat history and no phase.

| Guarantee | How |
|---|---|
| The agent cannot reach another element. | Its tools take no element id. |
| The element keeps its position. | Only the allowed fields can change. |
| A failed edit leaves no trace in the deck. | The system restores a copy of the deck from before the edit. |

## Rules that must stay true

| Rule | Reason |
|---|---|
| Only the start of the app creates the `Container`. | One owner closes the clients. |
| Set the model only in the run settings (`RunConfig`), not in an agent. | An agent that a tool starts then uses the same model. |
| Lock the project before you call `ProjectRunner`. The runner does not lock. Over HTTP, `lock_project` does it. | Two turns must not write at the same time. |
| A stream always ends with `Done`. An error is an event. | The client has one way to finish. |
| Change `deck.json` only with `DeckRepository.commit`. | Each change gets the next revision number. |
| `SlideOps` changes the plan and the deck together. If a step fails, it restores both. | The two must not disagree. |

## Read more

- [Deck generation](deck-generation.md)
- [Visual agent](visual-agent.md)
- [HTTP API](http-api.md)
- [AI rules](../rules/ai/README.md): tools, context, streams, and sessions.
- [Template rules](../rules/python/templates.md): prompts.
