# Run Context

`ProjectContext` gives the tools of one chat turn their collaborators. The model does not see it.

- Create a new context for each turn, with `ProjectContext.create`.
- Put shared collaborators and the state of one turn in it. Do not put settings, clients, or secrets in it.
- Change a counter only through a method of the context, for example `count_plan_check`.
- The context is a leaf: it imports no tool, factory, or engine. An import-linter contract checks this. For a collaborator that it cannot import, use a `Protocol`, for example `DeckRuns`.
- A tool reads it as `call.context`.
- A service that a tool uses has a `from_context` class method. The tool builds the service for each call.
- When a run must change one item only, put the id of the item in the context, not in the arguments of a tool.
