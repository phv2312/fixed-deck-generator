# Slide Deck Generator

[![pre-commit](https://github.com/phv2312/fixed-deck-generator/actions/workflows/pre-commit.yml/badge.svg)](https://github.com/phv2312/fixed-deck-generator/actions/workflows/pre-commit.yml)
[![pytest](https://github.com/phv2312/fixed-deck-generator/actions/workflows/pytest.yml/badge.svg)](https://github.com/phv2312/fixed-deck-generator/actions/workflows/pytest.yml)


Slide Decks makes a slide deck from a chat. An LLM interview agent asks questions and writes a
plan. A deck generator fills one fixed template for each slide. A deterministic engine places
every element and renders one self-contained HTML file.

You can upload your own pictures in the chat and mention one, for example `Use @u1 on the title
slide`.

```mermaid
flowchart LR
    Chat[Chat] --> Interview[Interview agent]
    Interview --> Plan[Plan]
    Interview -.-> Visual[Visual agent<br/>SVG to PNG]
    Visual -.-> Gen
    Plan --> Gen[DeckGenerator]
    Gen --> Specs[Slide specs]
    Specs --> Builders[Builders]
    Builders --> Deck[Deck]
    Deck --> HTML[HTML]
    Deck -.-> Check[DeckChecker]
    Check -.-> Gen
```

## Why this project exists

Most LLM slide generators let the model invent the slide. The model picks the elements, their
sizes, and their positions. Each run gives a different result. The same content can look
different each time. The slides often break slide conventions: titles move, spacing changes, and
elements overlap or do not align. The user cannot trust the output, and the deck does not look
like one deck.

This project removes that freedom. It defines a fixed set of slide **families** and **kinds**:

- A **family** is a group of slides for one purpose. Examples are `analytics`, `body`, `diagram`,
  and `layout`.
- A **kind** is one exact slide template in a family. A kind has a fixed structure and a fixed
  list of parameters. A deterministic builder owns its layout.

The LLM only does two things. It chooses a kind that fits the content. Then it fills the
parameters of that kind. It does not draw or position anything. Thus a slide follows the same
conventions each time, and a deck looks consistent from the first slide to the last.

See the [slide catalog](docs/slide-catalog/README.md) for every family and kind.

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

## Examples

The [examples/](examples/) folder has short Python scripts that use the engine and the agents
without the HTTP API. Run them from the repository root:

```bash
uv run python -m examples.edit_element
```

Each script writes its project and an HTML preview to `examples/out/`, which git ignores. A
script that calls the model needs the Azure OpenAI values in `.env`.

| Script | What it shows | Model |
|---|---|---|
| [build_deck_from_plan](examples/build_deck_from_plan.py) | Build a whole deck from an approved plan. | yes |
| [rebuild_one_slide](examples/rebuild_one_slide.py) | Rebuild one slide with an instruction. | yes |
| [edit_deck](examples/edit_deck.py) | Add a slide from a template, and remove a slide. | no |
| [edit_element](examples/edit_element.py) | Edit text, style, a table and a chart by code. | no |
| [edit_element_with_ai](examples/edit_element_with_ai.py) | Edit a table with an instruction in plain words. | yes |
| [visual_agent](examples/visual_agent.py) | Draw a diagram with the visual agent (needs Chrome). | yes |
| [upload_image](examples/upload_image.py) | Upload a picture and show it on a slide. | yes |
| [chat_turn](examples/chat_turn.py) | Send one chat message and print the events. | yes |
| [list_slide_kinds](examples/list_slide_kinds.py) | List the slide kinds and templates. | no |

## Documentation

| Document | Content |
|---|---|
| [docs/architecture/](docs/architecture/README.md) | How the system is built. |
| [docs/builder-authoring.md](docs/builder-authoring.md) | How to add or change a slide kind. |
| [docs/scenarios/](docs/scenarios/README.md) | How to use the app, in steps. Also a light smoke test. |
| [docs/slide-catalog/](docs/slide-catalog/README.md) | Every slide kind, with parameters and previews. |
| [docs/rules/](docs/rules/) | Coding, testing, documentation, and commit rules. |
| [CLAUDE.md](CLAUDE.md) | Entry point for humans and AI agents. |

## Contributing

1. Read [CLAUDE.md](CLAUDE.md) and the rule file for your task in [docs/rules/](docs/rules/).
2. Make your change. Add or update tests. Mirror the source layout in `tests/`.
3. Update the matching document in `docs/`. Do not edit `docs/slide-catalog/` by hand.
4. Run all checks. All of them must pass. GitHub Actions runs the same checks (`pre-commit` and
   `pytest`) on every push to `main` and every pull request to `main`:

   ```bash
   uv run ruff check
   uv run ruff format --check
   uv run ty check
   uv run pytest
   ```

5. Commit with a Conventional Commits subject and a GPG signature. See
   [docs/rules/git-commit.md](docs/rules/git-commit.md).
