# Architecture

This folder shows how the system is built. Read it before you change more than one module.

| Page | Content |
|---|---|
| [slide-html.md](slide-html.md) | What a slide is, the contract that its HTML must follow, and the checks. |
| [agent-layer.md](agent-layer.md) | The agents, one chat turn, phases, project files and the rules that must stay true. |
| [deck-generation.md](deck-generation.md) | How `DeckGenerator` turns a plan into a deck. |
| [http-api.md](http-api.md) | The HTTP layer in `decks/api/`: call order, layout, locks, editing model, errors. |

## Purpose

The system makes a slide deck. It has two parts:

1. A **slide package** (`decks/slides/`). It checks the HTML of a slide, measures its layout in Chrome, and puts slides in a page. It uses no LLM.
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
    Writer --> Validator[SlideValidator]
    Validator --> Measurer[LayoutMeasurer<br/>Chrome]
    Measurer --> Critic[SlideCritic<br/>picture review]
    Critic --> Deck[(deck.json)]
    Validator -.->|issues| Writer
    Measurer -.->|issues| Writer
    Critic -.->|issues| Writer
```

| Stage | Input | Output | Code |
|---|---|---|---|
| Interview | Chat messages | `Plan` (`plan.json`) | `decks/agents/interview/` |
| Write | One `PlannedSlide` and the outline | The HTML of one slide | `decks/agents/deck/services/writer.py` |
| Check | The HTML of a slide | Issues | `decks/slides/validator.py`, `decks/slides/measure.py` |
| Review | A PNG of the slide | Issues | `decks/agents/deck/services/critic.py` |
| Save | The slides | `Deck` (`deck.json`) | `decks/agents/deck/services/generator.py` |

## Package map

| Path | Role |
|---|---|
| `decks/models/` | Shared Pydantic models. `slides.py` has `Slide` and `Deck`. Also `plan.py`, `theme.py`, `upload.py`, `usage.py`. |
| `decks/slides/` | The slide package: validator, Chrome measure and render, page template, stylesheet. |
| `decks/agents/` | The agent layer. |
| `decks/repos/` | The project repositories. |
| `decks/prompting/` | The Jinja2 wrapper for prompts. |
| `decks/settings.py` | Azure OpenAI, writer, critic and HTTP settings. |
| `decks/api/` | The HTTP API. See [http-api.md](http-api.md). |
| `decks/exceptions.py` | `AppError`, the base class of all errors. |

## Entry points

| Command | Use |
|---|---|
| `uv run uvicorn decks.api.main:create_app --factory` | The HTTP API. |
| `uv run python -m scripts.run_deck path/to/plan.json` | Generate a deck from a plan with the real model and Chrome. |

## Design decisions

- **The model writes the slide.** A fixed template limited the variety of slides. HTML and SVG let the model draw diagrams and free layouts.
- **Rules check the model.** The static rules and the Chrome measure find broken slides. The model gets the issues and writes again.
- **The same rules guard each write.** A slide from the model and a slide that a user edits pass the same `SlideValidator`.
- **The slide is editable.** The HTML is clean and semantic. The editor opens it in an `iframe` and changes the DOM.
- **A page is not stored.** `deck.json` holds only the theme and the HTML of each slide. The page (stylesheet, theme variables, page number, pictures) is made when a client asks for it.
- **Chrome is required to generate.** The measure and the critic need Chrome or Chromium. See [slide-html.md](slide-html.md).
- **One writer for each project.** The HTTP layer locks the project for each write. The lock is in memory, so run one worker.

## Rules

Read [CLAUDE.md](../../CLAUDE.md) and the files in [rules/](../rules/) before you change code.
