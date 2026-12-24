# Slide Deck Generator

[![pre-commit](https://github.com/phv2312/fixed-deck-generator/actions/workflows/pre-commit.yml/badge.svg)](https://github.com/phv2312/fixed-deck-generator/actions/workflows/pre-commit.yml)
[![pytest](https://github.com/phv2312/fixed-deck-generator/actions/workflows/pytest.yml/badge.svg)](https://github.com/phv2312/fixed-deck-generator/actions/workflows/pytest.yml)


![Demo: create a deck, answer the interview, approve the plan, and watch the slides appear](docs/images/demo.gif)

Slide Decks makes a slide deck from a chat. An LLM interview agent asks questions and writes a plan. Slide writer agents then write the HTML of each slide, with its own layout and diagrams. Rules and headless Chrome check each slide, and a reviewer judges it. You can then edit a slide in the browser, by hand or with an instruction in plain words.

## Quick start

```bash
uv sync
cp .env.example .env   # fill in CLAUDE_CODE_OAUTH_TOKEN, or the Azure OpenAI values
```

The agents run on a Claude subscription by default (`claude setup-token` gives the token). To use
Azure OpenAI, set `DECKS_AGENT_BACKEND=openai`.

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
2. Make your change. Do not add tests: see
   [docs/rules/common/testing.md](docs/rules/common/testing.md).
3. Update the matching document in `docs/`.
4. Run all checks. All of them must pass. GitHub Actions runs the same checks (`pre-commit` and
   `pytest`) on every push to `main` and every pull request to `main`:

   ```bash
   uv run ruff check
   uv run ruff format --check
   uv run ty check
   uv run pytest
   ```

   `uv run pytest` runs the smoke tests. `uv run pytest -m live` calls the real Claude.

5. Commit with a Conventional Commits subject and a GPG signature. See
   [docs/rules/common/git-commit.md](docs/rules/common/git-commit.md).
