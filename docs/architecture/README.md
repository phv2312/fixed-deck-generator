# Architecture

This folder shows how the system is built. Read it before you change more than one module.

| Page | Content |
|---|---|
| [slide-html.md](slide-html.md) | What a slide is, the contract that its HTML must follow, and the checks. |
| [agent-layer.md](agent-layer.md) | The agents, one chat turn, phases, project files and the rules that must stay true. |
| [deck-generation.md](deck-generation.md) | How a writer makes one slide of the plan. |
| [orchestration.md](orchestration.md) | How the deck agent directs the writers: inbox, runs, reports, questions. |
| [review.md](review.md) | The reviewer, the verdicts, the holds and the publish. |
| [routing.md](routing.md) | Which deployment writes a slide, the decision model, standing directives, knowledge, loops, the replay eval and the limits. |
| [programs.md](programs.md) | Research programs: the script of an agent, the sandbox, the journal and `fetch`. |
| [http-api.md](http-api.md) | The HTTP layer in `decks/api/`: call order, layout, locks, editing model, errors. |

## Purpose

The system makes a slide deck. It has two parts:

1. A **slide package** (`decks/slides/`). It measures the layout of a slide in Chrome, renders it, and puts slides in a page. It uses no LLM.
2. An **agent layer**. It turns a chat into a plan, and then a plan into slides. It uses LLM agents and calls the slide package.

The slide package does not know the agent layer. The agent layer calls the slide package.

A slide is one piece of HTML: a `<section class="slide">` element. The model writes it. The model chooses the layout, the diagram and the visual idea of each slide.

## Data flow

```mermaid
flowchart LR
    Chat[Chat] --> Interview[Interview agent]
    Interview --> Plan[(plan.json)]
    Plan --> Gen[DeckGenerator]
    Gen --> Writer[SlideWriter]
    Writer --> Measurer[LayoutMeasurer<br/>Chrome]
    Measurer --> Reviewer[SlideReviewer<br/>verdict]
    Reviewer --> Deck[(deck.json)]
    Measurer -.->|issues| Writer
    Reviewer -.->|fix findings| Writer
```

| Stage | Input | Output | Code |
|---|---|---|---|
| Interview | Chat messages | `Plan` (`plan.json`) | `decks/agents/interview/` |
| Write | One `PlannedSlide` and the outline | The HTML of one slide | `decks/agents/deck/services/writer.py` |
| Check | The HTML of a slide | Issues | `decks/slides/measure.py` |
| Review | A PNG and the HTML of the slide | A verdict | `decks/agents/deck/services/reviewer.py` |
| Save | The slides | `Deck` (`deck.json`) | `decks/agents/deck/services/generator.py` |

## Package map

| Path | Role |
|---|---|
| `decks/models/` | Shared Pydantic models. `slides.py` has `Slide` and `Deck`. Also `plan.py`, `theme.py`, `upload.py`, `usage.py`. |
| `decks/slides/` | The slide package: Chrome measure and render, page template, stylesheet. |
| `decks/agents/` | The agent layer. |
| `decks/repos/` | The project repositories. |
| `decks/programs/` | The sandbox and the runs of research programs. |
| `decks/jobs/` | The background run that generates a deck, and its SQLite store. |
| `decks/prompting/` | The Jinja2 wrapper for prompts. |
| `decks/settings.py` | Azure OpenAI, writer, reviewer and HTTP settings. |
| `decks/api/` | The HTTP API. See [http-api.md](http-api.md). |
| `decks/exceptions.py` | `AppError`, the base class of all errors. |

## Entry points

| Command | Use |
|---|---|
| `uv run uvicorn decks.api.main:create_app --factory` | The HTTP API. |
| `uv run python -m scripts.run_deck path/to/plan.json` | Generate a deck from a plan with the real model and Chrome. |
| `uv run python -m decks.audit` | List the caps, the holds and the overrides of the projects. |

## Design decisions

- **The model writes the slide.** A fixed template limited the variety of slides. HTML and SVG let the model draw diagrams and free layouts.
- **Rules check the model.** The Chrome measure finds broken slides. The model gets the issues and writes again.
- **The slide is editable.** The HTML is clean and semantic. The editor opens it in an `iframe` and changes the DOM.
- **A page is not stored.** `deck.json` holds only the theme and the HTML of each slide. The page (stylesheet, theme variables, page number, pictures) is made when a client asks for it.
- **Chrome is required to generate.** The measure and the reviewer need Chrome or Chromium. See [slide-html.md](slide-html.md).
- **One writer for each project.** The HTTP layer locks the project for each write. The lock is in memory, so run one worker.

## Rules

Read [CLAUDE.md](../../CLAUDE.md) and the files in [rules/](../rules/) before you change code.
