[← Architecture](README.md)

# Review

A **reviewer** judges each slide that a writer makes.

## The reviewer

`SlideReviewer` (`decks/agents/deck/services/reviewer.py`) gets the picture of the slide, its brief and the words of the user about it. It has no tools, so it cannot change anything. It does not see the conversation of the writer. It can use its own model (`DECKS_CLAUDE_REVIEWER_MODEL` or `AZURE_OPENAI_REVIEWER_DEPLOYMENT`).

It answers with a `Review`: `passed` and a list of findings. A `passed` answer with a `fix` or `ask` finding is refused.

| Kind | What happens |
|---|---|
| `fix` | It goes back to the writer. It counts against `writer_max_attempts`. |
| `ask` | The user gets a question, after a run or an added slide. The writer does not try again for it. |
| `note` | Nothing happens. No screen shows it. |

Each look is one new request: the brief and a picture 960 px wide, without the HTML. After a `fix`, the request also has the changed lines of the HTML and the open findings. It does not have the earlier looks, so a third look costs no more than a second one. The reviewer keeps these two things for one write of one slide.

## When there is no review

A reviewer that fails gives no review. The slide stays.

`DECKS_REVIEWER_ENABLED=false` (old name: `DECKS_CRITIC_ENABLED`) turns off the review.

An edit by hand is not reviewed.
