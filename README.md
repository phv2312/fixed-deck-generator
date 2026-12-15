# Slide Deck Generator

[![pre-commit](https://github.com/phv2312/fixed-deck-generator/actions/workflows/pre-commit.yml/badge.svg)](https://github.com/phv2312/fixed-deck-generator/actions/workflows/pre-commit.yml)
[![pytest](https://github.com/phv2312/fixed-deck-generator/actions/workflows/pytest.yml/badge.svg)](https://github.com/phv2312/fixed-deck-generator/actions/workflows/pytest.yml)


Slide Decks makes a slide deck from a chat. An LLM interview agent asks questions and writes a
plan. A slide writer agent then writes the HTML of each slide, with its own layout and diagrams.
Rules and headless Chrome check each slide, and a critic looks at its picture. You can then edit
a slide in the browser, by hand or with an instruction in plain words.

You can upload your own pictures in the chat and mention one, for example `Use @u1 on the title
slide`.

```mermaid
flowchart LR
    Chat[Chat] --> Interview[Interview agent]
    Interview --> Plan[Plan]
    Plan --> Gen[DeckGenerator]
    Gen --> Writer[SlideWriter]
    Writer --> Check[Rules and Chrome]
    Check --> Critic[SlideCritic]
    Critic --> Deck[deck.json]
    Check -.->|issues| Writer
    Critic -.->|issues| Writer
```

## Why this project exists

Fixed templates make slides that look alike and cannot show a diagram or a free layout. Free
generation without checks makes slides that break: text overflows, boxes overlap, colors clash.

This project lets the model write each slide as HTML and SVG. A contract keeps the result
consistent:

- A slide uses only the colors of the theme, the classes of the stylesheet, and a fixed canvas of
  1280 by 720 px.
- A static validator and a Chrome layout measure find broken slides. The writer gets the issues
  and writes the slide again.
- A critic looks at the picture of the slide and reports what a reader would see.
- The HTML is clean, so the editor can change a text, a table cell, or one block in place.

See [the slide HTML contract](docs/architecture/slide-html.md) and
[deck generation](docs/architecture/deck-generation.md).

## Quick start

```bash
uv sync
cp .env.example .env   # fill in the Azure OpenAI values
```

## Run the app

Start the API and the browser app in two terminals:

```bash
uv run uvicorn decks.api.main:create_app --factory   # API on http://localhost:8000, Swagger at /docs
cd frontend && npm install && npm run dev            # app on http://localhost:5173
```

The dev server sends `/api` to the API. See [frontend/README.md](frontend/README.md) for the
frontend commands.

## Generate a deck from a plan

Chrome or Chromium must be installed. Set `CHROME_PATH` when the app cannot find it. The script
uses the real model:

```bash
uv run python -m scripts.run_deck path/to/plan.json
```

## Documentation

| Document | Content |
|---|---|
| [docs/architecture/](docs/architecture/README.md) | How the system is built. |
| [docs/scenarios/](docs/scenarios/README.md) | How to use the app, in steps. Also a light smoke test. |
| [docs/rules/](docs/rules/) | Coding, testing, documentation, and commit rules. |
| [CLAUDE.md](CLAUDE.md) | Entry point for humans and AI agents. |

## Contributing

1. Read [CLAUDE.md](CLAUDE.md) and the rule file for your task in [docs/rules/](docs/rules/).
2. Make your change. Add or update tests. Mirror the source layout in `tests/`.
3. Update the matching document in `docs/`.
4. Run all checks. All of them must pass. GitHub Actions runs the same checks (`pre-commit` and
   `pytest`) on every push to `main` and every pull request to `main`:

   ```bash
   uv run ruff check
   uv run ruff format --check
   uv run ty check
   uv run pytest
   ```

5. Commit with a Conventional Commits subject and a GPG signature. See
   [docs/rules/common/git-commit.md](docs/rules/common/git-commit.md).
