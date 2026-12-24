[← Architecture](README.md)

# Review

A **reviewer** judges each slide that a writer makes.

## The reviewer

`SlideReviewer` (`decks/agents/deck/services/reviewer.py`) gets the picture of the slide, its brief and the rules of the user. It has no tools, so it cannot change anything. It does not see the conversation of the writer. It can use its own model (`DECKS_CLAUDE_REVIEWER_MODEL` or `AZURE_OPENAI_REVIEWER_DEPLOYMENT`).

It answers with a `Review`: a list of at most 5 findings that the writer can repair. Each finding goes back to the writer. It counts against `writer_max_attempts`. No finding means that the slide is good.

Each look is one new request: the brief and a picture 960 px wide, without the HTML and without the earlier looks.

## When there is no review

A reviewer that fails gives no review. The slide stays.

`DECKS_REVIEWER_ENABLED=false` turns off the review.

An edit by hand is not reviewed.
