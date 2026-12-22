[← Architecture](README.md)

# Review

A **reviewer** judges each slide that a writer makes.

## The reviewer

`SlideReviewer` (`decks/agents/deck/services/reviewer.py`) gets the picture of the slide, its HTML, its brief and the words of the user about it. It has no tools, so it cannot change anything. It has its own conversation, apart from that of the writer. It can use its own deployment (`AZURE_OPENAI_REVIEWER_DEPLOYMENT`).

It answers with a `Review`: `passed` and a list of findings. A `passed` answer with a `fix` or `ask` finding is refused.

| Kind | What happens |
|---|---|
| `fix` | It goes back to the writer. It counts against `writer_max_attempts`. |
| `ask` | The user gets a question, after a run or an added slide. The writer does not try again for it. |
| `note` | Nothing happens. No screen shows it. |

The first message of a conversation has the brief and the whole HTML. A later one has only the changed lines of the HTML, the open findings and the new picture. A conversation lasts for one write of one slide.

## When there is no review

A reviewer that fails gives no review. The slide stays.

`DECKS_REVIEWER_ENABLED=false` (old name: `DECKS_CRITIC_ENABLED`) turns off the review.

An edit by hand is not reviewed.
