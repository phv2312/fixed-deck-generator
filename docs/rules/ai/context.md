# Run Context

The run context gives tools and hooks the collaborators of one run. The SDK gives it to each tool as `ctx.context`. The SDK does not send it to the model.

The examples omit imports.

## One class for each kind of run

- Write the context as a `dataclass`. Name it `<Scope>Context`, for example `TicketContext`.
- Put collaborators in it: services, repositories, and the event sink. Do not put settings, clients, or secrets in it. A service holds the client.
- Create a new context for each run. Never share a context between runs. It can hold the state of one run, for example the event sink.
- Create it in a `create` class method. The method connects the services of the run from shared collaborators. Follow the rule for default collaborators in [dependency-injection.md](../python/dependency-injection.md).
- Read a value of the stored state in a method, for example `status()`. Do not copy it into a field, because a tool can change the state during the run. Do not use a `@property`, because the read is I/O. See [oop.md](../python/oop.md).

```python
@dataclass
class TicketContext:
    """Repositories, services, and the event sink of one ticket run."""

    repos: TicketRepos
    sink: EventSink
    replies: ReplyService

    def status(self) -> TicketStatus:
        """Return the current status of the ticket."""
        return self.repos.ticket.get().status

    @classmethod
    def create(cls, repos: TicketRepos, *, sink: EventSink | None = None) -> Self:
        """Connect the services of one run. Call it one time for each run."""
        sink = sink or EventSink()
        return cls(repos=repos, sink=sink, replies=ReplyService(repos, sink))
```

## Scope by context, not by arguments

When a run must change one item only, put the id of the item in the context. Do not give the tools an id parameter. The model then cannot change another item, even with a wrong argument.

```python
@dataclass
class ReplyContext:
    """One reply draft. Its tools act on ``ticket_id`` only."""

    replies: ReplyService
    ticket_id: str


@function_tool(failure_error_function=tool_error)
def set_reply(ctx: RunContextWrapper[ReplyContext], text: str) -> str:
    """Replace the draft reply of the ticket."""
    return ctx.context.replies.set_draft(ctx.context.ticket_id, text).model_dump_json()
```

## Rules for tools

- A tool gets each collaborator from `ctx.context`. It never uses module-level state or a Container.
- Annotate the first parameter of a tool as `RunContextWrapper[<Scope>Context]`. `function_tool` finds the context parameter from this annotation.
- Do not use a `type` statement alias for this annotation. `function_tool` does not resolve it (version 0.25). In strict mode, it raises `UserError` when it decorates the tool. With `strict_mode=False`, it puts the context into the schema of the tool as a parameter. A plain assignment alias works. This is an exception to the PEP 695 rule in [coding-style.md](../python/coding-style.md).

## Checklist

- [ ] Is there a new context for each run?
- [ ] Does the context hold collaborators only, with no settings or secrets?
- [ ] When a run acts on one item, is its id in the context and not in the tool parameters?
