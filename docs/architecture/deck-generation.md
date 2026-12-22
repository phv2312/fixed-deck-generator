[← Architecture](README.md)

# Deck generation

The writers turn an approved plan into `deck.json`: the model writes one HTML slide for each plan slide. The background runs that start them are in [orchestration](orchestration.md). The code of one slide is in `decks/agents/deck/services/`.

## How it works

1. A plan that is incomplete or not approved is refused.
2. A run makes one `SlideBrief` for each slide: the slide, the outline, the audience, the theme, the pictures, the messages of the user and the takeaways of the slides that it waited for.
3. `DeckGenerator.write` gives the brief to the `SlideWriter`. The slides are written in parallel.
4. The run merges the slides into the deck with the next revision.

## The writer loop for one slide

`SlideWriter.write` tries up to `writer_max_attempts` times (default 3). Each try is one model answer.

```mermaid
sequenceDiagram
    participant W as SlideWriter
    participant M as Writer agent
    participant K as SlideChecker
    participant C as SlideReviewer
    loop until no error, or the tries end
        W->>M: brief, or the issues of the last try
        M-->>W: reply with a section
        W->>W: SlideHtml.parse
        W->>K: Chrome measure
        K-->>W: issues
        opt no error and the reviewer is on
            W->>C: PNG and brief of the slide
            C-->>W: findings
        end
    end
```

| Step | Cost | Runs when |
|---|---|---|
| `SlideHtml.parse` | None | Always. A reply with no `<section>` is an `error` issue. A JSON report ends the tries: see [reports](orchestration.md#reports). |
| Picture check (`SlideBrief.picture_issues`) | None | Always. The slide must show its picture. |
| `LayoutMeasurer` | Chrome | Always. |
| `SlideReviewer` | One model call with an image | The earlier steps found no error, and `reviewer_enabled` is true. |

- Each `fix` finding of the reviewer is an `error` issue. See [review](review.md).
- A try with an `error` issue gets the issues in the next message, in the same conversation.
- The writer keeps the try with the fewest errors. When the tries end, it returns that try with its issues.
- When no try gave a section, `SlideNotWrittenError` is raised. The run then holds the slide and uses a plain slide (`SlidePlaceholder`) with the plan title and takeaway.
- A reviewer that fails gives no review. The slide stays.
- A gate limits the slides that the writer makes at once to `writer_concurrency` (default 4), across all callers.

## The prompts

| File in `decks/agents/deck/templates/` | Job |
|---|---|
| `slide_writer.j2` | The contract of the slide, the colors by meaning, and the examples. |
| `slide_brief.j2` | The request for one slide. |
| `slide_retry.j2` | The issues of the last try. |
| `slide_reviewer.j2`, `slide_review.j2`, `slide_review_again.j2` | The instructions of the reviewer, its first request and its later requests. |
| `deck.j2` | The instructions of the deck agent. |

The examples are in `decks/agents/deck/fewshot/`. Each has a `.json` input and a `.html` output.

## Without a run

`DeckGenerator.rewrite(plan, slide_id, instruction, directives=...)` writes one slide in the request. Only the "add a slide with AI" action of the editor uses it. `DeckGenerator.set_theme` changes the theme of the plan and the deck and checks every slide. No model writes: slides name colors only by CSS variables.

## Token budget

In a chat turn, the tokens go to the `UsageMeter` of the turn. A run stores them after each slide. Before each model call, the budget check runs. See [token budget](agent-layer.md#token-budget).

## Settings

The settings are `DECKS_WRITER_MAX_ATTEMPTS` (3), `DECKS_WRITER_CONCURRENCY` (4), `DECKS_REVIEWER_ENABLED` (true, see [review](review.md#when-there-is-no-review)) and the model of the reviewer, `DECKS_CLAUDE_REVIEWER_MODEL` or `AZURE_OPENAI_REVIEWER_DEPLOYMENT` (the model of the writer). See [routing](routing.md) for the deployments by difficulty.
