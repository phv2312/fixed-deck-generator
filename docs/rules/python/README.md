# Python rules

| Rule | Apply it when |
|---|---|
| [oop.md](./oop.md) | You add a function or a method, or you decide where logic about a model goes. Non-negotiable. |
| [coding-style.md](./coding-style.md) | You write any code. |
| [docstrings.md](./docstrings.md) | You write a docstring or a comment, or you remove one. |
| [tooling.md](./tooling.md) | You change the lint, type, or import checks, or you start a project. |
| [modular-design.md](./modular-design.md) | You add a module, a feature, or an error class, or you start a project. |
| [design-patterns/](./design-patterns/README.md) | You add variants of one task, code that reads or writes persistent data, or file storage on disk or S3. |
| [dependency-injection.md](./dependency-injection.md) | You create services, repositories, strategies, clients, or resources, or you decide what a class receives. |
| [templates.md](./templates.md) | You produce multi-line text such as prompts, HTML, or Markdown. |
| [concurrency.md](./concurrency.md) | You run work in parallel, or you set a limit, a pool, or an executor. |
| [logging.md](./logging.md) | You add a log event, or you configure logging. |

## Stack

This is the default stack of these rules: Python 3.12 or later, uv, ruff, ty, pytest, pydantic, structlog, and Jinja2. They apply to a CLI, a library, a service, or a script.

## Checks

```bash
uv run ruff check
uv run ruff format --check
uv run ty check
uv run lint-imports   # needs import-linter. Required when the project has import contracts.
uv run pytest         # when the project has tests
```

No rule requires a new unit test. Tests that exist must pass.
