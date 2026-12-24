[← Architecture](README.md)

# Deck generation

The writers turn an approved plan into `deck.json`: the model writes one HTML slide for each plan slide. [Orchestration](orchestration.md) says who starts them.

## The writer of one slide

The writer is an agent with one tool, `read_brief`, and one output, `save_slide`. Saving the slide is how its run ends.

```mermaid
sequenceDiagram
    participant W as Writer agent
    participant S as SlideWriting
    participant K as LayoutMeasurer
    participant C as SlideReviewer
    W->>S: read_brief(slide id)
    S-->>W: plan slide, outline, theme, pictures, directives, current HTML
    loop until no issue, or the tries end
        W->>S: save_slide(slide id, html)
        S->>K: Chrome measure
        opt no issue and the reviewer is on
            S->>C: PNG and brief of the slide
        end
        S-->>W: the issues, as a retry
    end
    S->>S: put the slide into deck.json
```

| Step | Cost | Runs when |
|---|---|---|
| `SlideHtml.parse` | None | Always. HTML with no `<section>` goes back to the writer. |
| Picture check (`SlideBrief.picture_issues`) | None | Always. The slide must show its picture. |
| `LayoutMeasurer` | Chrome | Always. |
| `SlideReviewer` | One model call with an image | The earlier steps found no issue, and `reviewer_enabled` is true. |

- Each finding of the [reviewer](review.md) is an issue.
- A slide with issues goes back to the writer, up to `writer_max_attempts` (3) tries. The last try is saved with its problems: a slide with a flaw beats no slide.
- When Chrome fails, the slide is saved without a check, and the log says so.
- A save holds the deck lock of the project (`DeckRepository.lock`), which the editor also takes. The slides keep the order of the plan.
- A transient error of the model service is tried again (`RetryOnModelErrors`, `WRITER_MODEL_TRIES`).

## The prompts

| File in `decks/agents/deck/templates/` | Job |
|---|---|
| `slide_writer.j2` | The contract of the slide, the colors by meaning, and the examples. |
| `slide_brief.j2` | The request for one slide. |
| `slide_retry.j2` | The issues of the last try. |
| `slide_reviewer.j2`, `slide_review.j2` | The instructions of the reviewer and its request. |
| `deck.j2` | The instructions of the deck agent. |

The examples are in `decks/agents/deck/fewshot/`. Each has a `.json` input and a `.html` output.

## A slide that the user adds with AI

The editor inserts a plain slide and runs one writer in the request. When the writer fails, the slide is removed again. `DeckChecks.set_theme` changes the theme of the plan and the deck and checks every slide. No model writes: slides name colors only by CSS variables.

## Token budget

A writer stores the tokens of each model call, and checks the budget before the next one. See [token budget](agent-layer.md#token-budget).

## Settings

`DECKS_WRITER_MAX_ATTEMPTS` (3), `DECKS_WRITER_CONCURRENCY` (4), `DECKS_REVIEWER_ENABLED` (true, see [review](review.md#when-there-is-no-review)). See [models](routing.md#models) for the model of the reviewer.
