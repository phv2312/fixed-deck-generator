# Run Context

The run context gives tools and hooks the collaborators of one run. The SDK gives it to each tool as `ctx.context`. The SDK does not send it to the model.

The examples omit imports.

## One class for each kind of run

- Write the context as a `dataclass`. Name it `<Scope>Context`, for example `TicketContext`.
- Put the shared collaborators of the run in it: repositories, the event sink, the `RunConfig`, and read-only helpers such as a catalog. Do not put settings, clients, or secrets in it. A service holds the client.
- Do not put a service in it. A service builds itself from the context. See "Services from the context".
- Create a new context for each run. Never share a context between runs. It can hold the state of one run, for example the event sink.
- Create it in a `create` class method. The method collects the shared collaborators of the run. Follow the rule for default collaborators in [dependency-injection.md](../python/dependency-injection.md).
- The context is a leaf of the layers. It imports repositories, models, and helpers only. It never imports a service, a tool, or a factory. An import-linter `forbidden` contract checks this.
- When a service from the context needs an object that the context cannot import, type the field with a `Protocol`. See [dependency cycles](../python/modular-design.md#dependency-cycles).
- Read a value of the stored state in a method, for example `status()`. Do not copy it into a field, because a tool can change the state during the run. Do not use a `@property`, because the read is I/O. See [oop.md](../python/oop.md).

```python
@dataclass
class TicketContext:
    """Repositories and the event sink of one ticket run."""

    repos: TicketRepos
    sink: EventSink

    def status(self) -> TicketStatus:
        """Return the current status of the ticket."""
        return self.repos.ticket.get().status

    @classmethod
    def create(cls, repos: TicketRepos, *, sink: EventSink | None = None) -> Self:
        """Collect what one run shares. Call it one time for each run."""
        return cls(repos=repos, sink=sink or EventSink())
```

## Services from the context

A service that a tool uses has a `from_context` class method. The method takes the collaborators of the service from the context and calls the constructor. The tool builds the service in its body.

```python
class ReplyService:
    def __init__(self, repos: TicketRepos, sink: EventSink) -> None:
        self._repos = repos
        self._sink = sink

    @classmethod
    def from_context(cls, ctx: TicketContext) -> Self:
        return cls(ctx.repos, ctx.sink)
```

- The service imports the context class for this method. The context never imports the service.
- A service that a tool and an HTTP route both use has the usual constructor. The route does not need a context.
- A tool builds a new service for each call. Thus a service keeps no state between calls. Keep a count in the context. See "State of one run".

## State of one run

The context can hold a counter that limits one run, for example the calls of an expensive tool. Change it only through a method of the context, so that the tool stays thin.

```python
@dataclass
class TicketContext:
    repos: TicketRepos
    sink: EventSink
    refunds_left: int = MAX_REFUNDS

    def use_refund(self) -> int:
        """Count one refund and return how many are left. Raise when none are left."""
        if self.refunds_left <= 0:
            raise RefundBudgetExceededError(self.repos.ticket_id)
        self.refunds_left -= 1
        return self.refunds_left
```

A counter in the context ends with the run. A limit for all runs of one ticket is stored state. See [tools.md](./tools.md).

## Scope by context, not by arguments

When a run must change one item only, put the id of the item in the context. Do not give the tools an id parameter. The model then cannot change another item, even with a wrong argument.

```python
@dataclass
class ReplyContext:
    """One reply draft. Its tools act on ``ticket_id`` only."""

    repos: TicketRepos
    sink: EventSink
    ticket_id: str


@function_tool(failure_error_function=tool_error)
def set_reply(ctx: RunContextWrapper[ReplyContext], text: str) -> str:
    """Replace the draft reply of the ticket."""
    replies = ReplyService(ctx.context.repos, ctx.context.sink)
    return replies.set_draft(ctx.context.ticket_id, text).model_dump_json()
```

## Rules for tools

- A tool gets each collaborator from `ctx.context`. It never uses module-level state or a Container.
- Annotate the first parameter of a tool as `RunContextWrapper[<Scope>Context]`. `function_tool` finds the context parameter from this annotation.
- Do not use a `type` statement alias for this annotation. `function_tool` does not resolve it (version 0.25). In strict mode, it raises `UserError` when it decorates the tool. With `strict_mode=False`, it puts the context into the schema of the tool as a parameter. A plain assignment alias works. This is an exception to the PEP 695 rule in [coding-style.md](../python/coding-style.md).

## Checklist

- [ ] Is there a new context for each run?
- [ ] Does the context hold shared collaborators only, with no service, settings, or secrets?
- [ ] Does each counter of one run change only through a method of the context?
- [ ] When a run acts on one item, is its id in the context and not in the tool parameters?
