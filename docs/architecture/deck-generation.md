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
6. It sends a `SlideReady` event after each slide, and `DeckReady` at the end.

`SlideReady` has the position, the total, the slide id, the HTML of the section, and `stood_in`. A client shows it as a preview. The slides finish in any order, so the client places each one by its position. The deck is saved once, at the end. A client that leaves early loses the slides.

Every call rebuilds the whole deck. A failure sets the phase back to its old value.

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

The writer and the critic add their tokens to the `UsageMeter` of the turn. Before each model call, the budget check runs. See [token budget](agent-layer.md#token-budget).

## Settings

The settings are `DECKS_WRITER_MAX_ATTEMPTS` (3), `DECKS_WRITER_CONCURRENCY` (4) and `DECKS_CRITIC_ENABLED` (true).
