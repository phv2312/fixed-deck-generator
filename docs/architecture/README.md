# Architecture

This folder shows how the system is built. Read it before you change more than one module. Use [../builder-authoring.md](../builder-authoring.md) to add a slide type. Use [../slide-catalog/](../slide-catalog/README.md) for the list of slide types.

| Page | Content |
|---|---|
| [deck-engine.md](deck-engine.md) | How a slide spec becomes HTML, and the rules that must stay true. |
| [agent-layer.md](agent-layer.md) | The agents, one chat turn, phases, project files and the rules that must stay true. |
| [deck-generation.md](deck-generation.md) | How `DeckGenerator` turns a plan into a deck. |
| [visual-agent.md](visual-agent.md) | How the interview agent makes diagrams and mockups. |
| [http-api.md](http-api.md) | The HTTP layer in `decks/api/`: call order, layout, locks, errors. |

## Purpose

The system makes a slide deck. It has two parts:

1. A **deck engine**. It turns a JSON deck spec into positioned elements, and then into self-contained HTML. It uses no LLM.
2. An **agent layer**. It turns a chat into a plan, and then a plan into a deck spec. It uses LLM agents and calls the deck engine.

The engine does not know the agent layer. The agent layer calls the engine.

## Data flow

```
chat ──► interview agent ──► Plan ──► DeckGenerator ──► slide specs ──► builders ──► Deck ──► HTML
                              │            ▲                                          │
                              │            └── DeckChecker, LayoutFitter ◄────────────┘
                              └── visual agent ──► SVG ──► PNG asset ──► figure slide
```

| Stage | Input | Output | Code |
|---|---|---|---|
| Interview | Chat messages | `Plan` (`plan.json`) | `decks/agents/` |
| Fill | `PlannedSlide` of the plan | Slide spec (one pydantic model per kind) | `decks/agents/deck/services/generator.py` |
| Stage 1: build | `DeckSpec` | `Deck` (`deck.json`) | `decks/builders/` |
| Stage 2: render | `Deck` | One HTML file | `decks/render/htmldoc/services.py` |

## Package map

| Path | Role |
|---|---|
| `decks/models/` | Shared Pydantic models: `elements.py`, `chart.py`, `plan.py`, `build.py`, `theme.py`, `base.py` and `slides.py`. The spec of each slide kind is in `decks/builders/<family>/<kind>/spec.py`. |
| `decks/builders/` | One builder class for each slide kind, grouped by family. Also the registry. |
| `decks/builders/charts/` | The shared chart renderer. |
| `decks/render/` | HTML renderer and the review gallery. |
| `decks/agents/` | The agent layer. |
| `decks/repos/` | The project repositories. |
| `decks/visuals/` | The visual agent: SVG check, Chrome measure, PNG render. |
| `decks/prompting/` | The Jinja2 wrapper for prompts. |
| `decks/design.py` | Design tokens: canvas size, type scale, spacing. |
| `decks/text_metrics.py` | Text size estimate. Builders and the checker share it. |
| `decks/settings.py` | Azure OpenAI and HTTP settings. |
| `decks/api/` | The HTTP API. See [http-api.md](http-api.md). |
| `decks/exceptions.py` | `AppError`, the base class of all errors. |

## Entry points

| Command | Use |
|---|---|
| `uv run uvicorn decks.api.main:create_app --factory` | The HTTP API. |

## Design decisions

- **The engine is deterministic.** A builder has fixed coordinates and uses no LLM. Thus a slide is the same each time.
- **The LLM fills parameters. It does not draw.** The spec model is the contract. A wrong spec fails validation, and the generator repairs it.
- **Layout errors cost no LLM call when possible.** `LayoutFitter` fixes overflow before the checker asks for a new fill.
- **Advice does not block.** `VarietyPolicy` returns advice in the tool result. It never stops `/approve`.
- **One writer for each project.** The HTTP layer locks the project for each write. The lock is in memory, so run one worker.
- **A slide makes one point.** Every body kind needs a `takeaway`. A kind that shows numbers needs a `source`. The spec enforces both, so the LLM cannot skip them.

## Rules

Read [AGENTS.md](../../AGENTS.md) and the files in [rules/](../rules/) before you change code.
