[← Architecture](README.md)

# Agent layer

The agent layer uses the OpenAI Agents SDK. It connects to Azure OpenAI through `AzureOpenAISettings`. The `Container` in `decks/container.py` creates the Azure client, the model, the `RunConfig`, the slide catalog, the two agents, the repositories, and the `ProjectRunner`. It closes the client when the app ends. Only an entry point builds the `Container`. The `RunConfig` is the only owner of the model. The agent factories set no model, and a sub-agent that a tool runs uses the `RunConfig` of the run that called it.

## Project storage

One folder holds one project. Each file has one repository class in `decks/repos/`:

| File | Repository | Content |
|---|---|---|
| `project.json` | `ProjectRepository` | Name and creation time. |
| `state.json` | `ProjectRepository` | `BuildState`: phase, revisions, build record of each slide. |
| `plan.json` | `ModelRepository[Plan]` | The plan: meta and a list of `SlideDraft`. |
| `deck.json` | `DeckRepository` | The built deck. |
| `chat.json` | `ChatRepository` | The chat history. It is an SDK `Session`. `chat.json` keeps all items. A turn loads only the newest items. The `history_limit` setting sets the count. The Container sets this in `run_config`. `HistoryTrimmer` then drops items before the first user message and shortens long tool outputs of earlier turns. |
| `assets/` | `AssetRepository` | Pictures from the visual agent. |

Each repository reads and writes through a `FileStorage` that is opened for one project (see [the storage rules](../rules/python/design-patterns/storages/README.md)). `LocalStorage` writes each object atomically. A plan and a deck store a picture as its key, `assets/v<n>.png`. `DeckService` reads the bytes and gives them to `HtmlRenderer` as data URIs.

## Packages

`decks/agents/` has one package for each agent: `deck/`, `interview/`, `element/` and `visual/`. A package holds its factories, tools, prompts, templates and services. Code that more than one of them uses is at the root of `decks/agents/` and in `decks/agents/services/` (`checker.py`, `deck_editor.py`, `revisions.py`, `slide_ops.py`). The repositories and their errors are in `decks/repos/`. `decks/visuals/` processes SVG and does not use the Agents SDK.

## Phases

`BuildState.phase` has six values:

```
draft ─► interviewing ─► review ─► approved ─► generating ─► generated
```

`ProjectRunner.agent_for(phase)` picks the agent. The **interview agent** owns `draft`, `interviewing` and `review`. The **deck agent** owns the later phases. Both agents share the chat session. Thus the deck agent sees every earlier question and answer.

## One chat turn

1. The caller gets the `Repos` of the project and builds a `ProjectContext` with `ProjectContext.create`. An unknown project raises `ProjectNotFoundError` here.
2. `ProjectRunner.start(query, context)` starts the turn as a task and returns the events of `context.sink`. The runner does not lock: over HTTP, the `lock_project` dependency does (see [http-api.md](./http-api.md)).
3. The task starts the agent with `Runner.run_streamed`.
4. `SdkEventMapper` maps SDK events to `StreamEvent` objects (`RunStarted`, `Status`, `Token`, `ToolStarted`, `ToolFinished`, `QuestionEvent`, `PlanUpdated`, `DeckProgress`, `DeckReady`, `ErrorEvent`, `Done`).
5. The stream always ends with `Done`. An error does not raise out of the stream. It arrives as an `ErrorEvent`. An agent-layer error gives its class name as `code`. Any other error is logged, and gives `InternalServerError` with a generic message.
6. When the client disconnects, the runner cancels the task. It waits for the task in a shielded scope with a time limit (`SHUTDOWN_SECONDS`), so the project lock stays held during the cleanup.

## Agents and tools

- `interview/factories.py` builds the interview agent. A question to the user ends its run. The system prompt comes from `InterviewPrompts.interview` in `decks/agents/interview/prompts.py`. It renders the template `decks/agents/interview/templates/interview.j2` with the slide catalog and the plan state.
- `deck/factories.py` builds the deck agent.
- `interview/tools.py` has the plan tools: `ask_user_question`, `set_meta`, `remove_meta`, `add_plan_slide`, `add_plan_slides`, `update_plan_slide`, `remove_plan_slide`, `move_plan_slide` and `final_check`. Every plan tool returns a `next_action`. `REQUIRED_META` (`decks/models/plan.py`) names the facts that a new plan needs: `audience`, `slide_count` and `theme`. `Plan.theme` is `None` until it is set. Code that draws reads `Plan.effective_theme`, which falls back to the default theme.
- `deck/tools.py` has the deck tools: `generate_deck`, `check_deck`, `fix_slide`, `read_slide`, `update_element`, `set_text` and `set_table`. Each `fix_slide` call uses one of `MAX_REPAIRS` repairs of the project. `set_table` replaces the rows of a table. It adds or removes a row or a column, and `TableLayout` sizes the table again. `read_slide` lists the cells of a table in its `text` as a JSON list of rows, with no cut. The tool checks the rows before it saves them. It refuses uneven or empty rows. It keeps the highlights as they are.
- `visual/factories.py` builds the visual agents and wraps them as tools. `visual/tools.py` has their `save_visual` tool. See [visual-agent.md](visual-agent.md).
- **Tool results.** Each tool returns the JSON text of its result model (`model_dump_json()`). The SDK sends any other value as `str(value)`, which is not JSON. `parse_output` in `tool_outputs.py` reads a result back, for example in `stop_when_saved`.
- **Tool failures.** Each tool sets `failure_error_function=tool_error` (`tool_errors.py`). These errors come from the input of the model, so the model gets their message: an `AgentsError`, a `RepositoryError`, a `ModelError`, a pydantic `ValidationError` (each message, without the input values), and an SDK `ModelBehaviorError`. By default the SDK message only names the tool. Any other error is logged as `tool_failed`, and the model gets a generic text.

## Edit one element with AI

`POST …/elements/{id}/ai-edit` runs `ElementAiEditor` (`element/services.py`). It is not a chat turn: it has no chat history and no plan phase. One `ElementHandler` for each kind of element owns the agent, its checks and its request text: `table`, `chart` and `image.visual`. A new source of pictures adds a handler with a new key. It does not add an `if`.

- **One element.** `ElementContext` holds the slide and element ids. The tools of `element/tools.py` take no id, so the agent cannot reach another element. `DeckEditor` also checks, on each save, that the fields belong to the list of the kind (`TABLE_AI_FIELDS`, `CHART_AI_FIELDS`, `IMAGE_AI_FIELDS`). The box is in no list. A table may change `h`, `row_height` and `font_size`, because a table fits its rows.
- **Tools.** Table: `read_table`, `insert_row`, `delete_row`, `update_cell`, `set_table`. The row logic is in `Table.with_row_inserted`, `with_row_deleted` and `with_cell`, which move `highlight_row` with its row. Chart: `read_chart`, `set_chart`. A doughnut chart takes one series. Picture: `save_image` only. The run ends when `set_chart` or `save_image` saved, or when the agent replies.
- **Picture.** The agent gets the system prompt of the visual agent, the current SVG and the instruction. `VisualService.save` stores the new picture as `v<n+1>` with `parent` set to `v<n>`. The image then points at it and its `source` is `{kind: "visual", id}`. After the run, `VisualService.prune` deletes the pictures that have a `parent` and that neither the deck nor a plan slide uses. It needs Chrome.
- **Checks.** After a run, the layout errors of the element go back to the agent, at most `MAX_FIX_ROUNDS` times. A run that leaves the element as it was gives `ElementEditFailedError`.
- **Rollback.** `DeckService.ai_edit` takes a `DeckRevisions.snapshot` before the run. The tools commit each call. When the run fails or changes nothing, `DeckRevisions.restore` writes the deck and the build state back as they were.

## Services

| Service | Job |
|---|---|
| `InterviewService` | Edits the plan. Keeps the phase. Runs `final_check`. |
| `DeckGenerator` | Turns a plan into a deck. See [deck-generation.md](deck-generation.md). |
| `DeckEditor` | Edits single elements of a built deck: style, text, table rows, a chart spec, an image source. |
| `SlideOps` | Adds a slide from a template to a generated deck, and removes a slide. It changes the plan (`InterviewService` with `keep_phase`), the deck and the build state together, and restores all three when a step fails. The phase and the approval stay. No model runs. The HTTP `DeckService` uses it under the project lock. |
| `DeckRevisions` | The only writer of `deck.json`, through `DeckRepository`. `commit` saves the next revision and the build state, and marks an edited slide. It also takes and restores a snapshot for the rollback of an AI edit. The generator, `DeckEditor` and the HTTP `DeckService` use it. |
| `ElementAiEditor` | Runs one small agent on one table, chart or visual picture, for the AI edit of the editor. |
| `DeckChecker` | Checks slides: empty, bounds, text overflow, numbers. |
| `LayoutFitter` | Lowers the font size of a text that overflows its box. |
| `VarietyPolicy` | Gives advice on the variety rules. It never blocks. |
| `SlideFallback` | Builds a plain `content` slide when a fill fails. |
| `EventSink` | Carries events from the services to the stream. |

## The slide catalog

`SlideCatalog` reads the registry. `SlideCatalog.prompt` has one line for each kind: the description and the required fields. The interview agent reads it. The interview agent chooses the kind of every slide.

## Prompt templates

Every system prompt is a Jinja2 template. Do not build a prompt with `str.format` or with string concatenation.

- `PromptTemplates` in `decks/prompting/services.py` renders the templates of one directory. It does not escape text. It raises an error when a variable is missing.
- Each agent package has a prompt class in `prompts.py` and its templates in `templates/`: `DeckPrompts` (`deck.j2`, `fill.j2`), `InterviewPrompts` (`interview.j2`) and `ElementPrompts` (`element_*.j2`).
- `VisualPromptBuilder.system` in `decks/visuals/prompts.py` renders `system.j2` in `decks/visuals/guidelines/`. This template includes `core.md.j2` and the section of the picture kind. `VisualPromptBuilder.request` stays in code, because it computes the JSON of the request.
- A value that you give to a template is inserted as it is. A brace in the value is safe.
