[← Architecture](README.md)

# Deck generation

`DeckGenerator` turns an approved plan into `deck.json`. The model writes one HTML slide for each plan slide. The code is in `decks/agents/deck/services/`.

## How it works

`DeckGenerator.generate(plan)` works in this order. The caller loads the plan. The generator reads and writes only `deck.json` and `state.json`.

1. It refuses a plan that is incomplete or not approved.
2. It sets the phase `generating`.
3. It makes one `SlideBrief` for each plan slide: the slide, the outline of the deck, the audience, the theme and the pictures.
4. It gives the briefs to the `SlideWriter`. The slides are written in parallel.
5. It saves the deck with the next revision and sets the phase `generated`.
6. It sends a `SlideReady` event after each slide, and `DeckReady` at the end. A background run has no reader for them: the client reads the run instead.

`SlideReady` has the position, the total, the slide id, the HTML of the section, and `stood_in`. A chat turn sends it for `add_slides`. The slides finish in any order, so the client places each one by its position. The deck is saved once, at the end.

Every call rebuilds the whole deck. A failure sets the phase back to its old value.

## The background run

A generation takes minutes, so it must not depend on an open request: the `generate_deck` tool does not write slides in the chat turn. It starts a run of `DeckJobs` (`decks/jobs/`) and returns its `run_id`. A project has one running run at a time.

`RunGenerator` is the `DeckGenerator` of a run. It adds these rules.

- Each written slide is stored with the run. After a restart, the server goes on with the running runs and writes only the missing slides.
- The tokens of each slide are stored when the slide is done.
- A slide that cannot be written is **held**: it gets a plain slide, and the other slides go on. A retry writes only the held slides that still show the plain slide: a slide that the user changed or added stays.

| Hold | Cause |
|---|---|
| `provider` | The model service failed for `DECKS_PROVIDER_RETRY_SECONDS` (1800). The run waits longer after each try. |
| `budget` | The project used its token budget. |
| `crashed` | The process stopped three times while it wrote the slide. After a stop, the run writes one slide at a time. |
| `error` | The writer gave no slide, or any other failure. The server log has it. |

- The run takes the project lock only to save the deck. A slide that changed during the run stays as the user left it, a deleted slide stays deleted, and the order follows the plan.
- A cancel stops the model calls. The written slides stay in the run, and the deck does not change.

The runs are in `runs.db` in the projects folder, one JSON document for each run. This differs from two [backend rules](../rules/backend/README.md): the store uses `sqlite3` of the standard library, not SQLAlchemy and Alembic, and the job does not use Temporal. The app is one process with one table.

## The writer loop for one slide

`SlideWriter.write` tries up to `writer_max_attempts` times (default 3). Each try is one model answer.

```mermaid
sequenceDiagram
    participant W as SlideWriter
    participant M as Writer agent
    participant K as SlideChecker
    participant C as SlideCritic
    loop until no error, or the tries end
        W->>M: brief, or the issues of the last try
        M-->>W: reply with a section
        W->>W: SlideHtml.parse
        W->>K: Chrome measure
        K-->>W: issues
        opt no error and the critic is on
            W->>C: PNG of the slide
            C-->>W: issues from the review
        end
    end
```

| Step | Cost | Runs when |
|---|---|---|
| `SlideHtml.parse` | None | Always. A reply with no `<section>` is an `error` issue. |
| Picture check (`SlideBrief.picture_issues`) | None | Always. The slide must show its picture. |
| `LayoutMeasurer` | Chrome | Always. |
| `SlideCritic` | One model call with an image | The earlier steps found no error, and `critic_enabled` is true. |

- A try with an `error` issue gets the issues in the next message, in the same conversation.
- The writer keeps the try with the fewest errors. When the tries end, it returns that try with its issues.
- When no try gave a section, `SlideNotWrittenError` is raised. The generator then saves a plain slide (`SlidePlaceholder`) with the plan title and takeaway, and the report has a warning and the id in `failed`.
- A critic that fails gives only a warning. It does not block the slide.
- A gate limits the slides that the writer makes at once to `writer_concurrency` (default 4), across all callers.

## The prompts

| File in `decks/agents/deck/templates/` | Job |
|---|---|
| `slide_writer.j2` | The contract of the slide, the colors by meaning, and the examples. |
| `slide_brief.j2` | The request for one slide. |
| `slide_retry.j2` | The issues of the last try. |
| `slide_critic.j2`, `slide_review.j2` | The instructions and the request of the critic. |
| `deck.j2` | The instructions of the deck agent. |

The examples are in `decks/agents/deck/fewshot/`. Each has a `.json` input and a `.html` output.

## Rewrite one slide

`DeckGenerator.rewrite(plan, slide_id, instruction)` writes one slide again. The brief carries the instruction and the current HTML. The result replaces the slide and gets the next revision. It returns the issues that remain.

## Token budget

In a chat turn, the writer and the critic add their tokens to the `UsageMeter` of the turn. A run stores them after each slide. Before each model call, the budget check runs. See [token budget](agent-layer.md#token-budget).

## Settings

The settings are `DECKS_WRITER_MAX_ATTEMPTS` (3), `DECKS_WRITER_CONCURRENCY` (4), `DECKS_CRITIC_ENABLED` (true) and `DECKS_PROVIDER_RETRY_SECONDS` (1800).
