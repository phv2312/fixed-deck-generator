[← Architecture](README.md)

# Review and publish

A **reviewer** judges each slide. The user publishes one revision of the deck. A slide that nobody judged, or that has a problem, stops the publish until the user lets it pass.

## The reviewer

`SlideReviewer` (`decks/agents/deck/services/reviewer.py`) gets the picture of the slide, its HTML, its brief and the words of the user about it. It has no tools, so it cannot change anything. It has its own conversation, apart from that of the writer. It can use its own deployment (`AZURE_OPENAI_REVIEWER_DEPLOYMENT`).

It answers with a `Review`: `passed` and a list of findings. A `passed` answer with a `fix` or `ask` finding is refused.

| Kind | What happens |
|---|---|
| `fix` | It goes back to the writer. It counts against `writer_max_attempts`. |
| `ask` | The user gets a question, after a run, a review or an added slide. The writer does not try again for it. |
| `note` | It stays in the verdict. No screen shows it. |

The first message of a conversation has the brief and the whole HTML. A later one has only the changed lines of the HTML, the open findings and the new picture. A conversation lasts for one write of one slide.

## Verdicts

A **verdict** is a review with the hash of the theme and the HTML that the reviewer saw. One changed character, or another theme, has another hash. Thus an old verdict does not count. `reviews.json` of the project holds the verdicts and the overrides.

A reviewer that fails gives no verdict. The slide stays.

`DECKS_REVIEWER_ENABLED=false` (old name: `DECKS_CRITIC_ENABLED`) turns off the review during writing. The slides then have no verdict. `POST …/review` still calls the model, because the user asks for it.

After an edit by hand, `POST …/review` reviews only the slides without a verdict. It writes no slide. It takes the project lock, so that a slide is not paid for twice, and a chat message gets 409 meanwhile. While a run of the writers is in progress, it reviews nothing.

## Holds

`decks/models/holds.py` has one rule for each hold code: the reason, the way forward, and `soft` or `fixed`. The user can override a `soft` hold. The server makes the list of holds again for each request. It does not store them.

| Publish hold | Kind | Cause |
|---|---|---|
| `placeholder` | soft | The slide is still a plain stand-in with the texts of the plan. An edit of a text ends that. |
| `layout` | soft | Chrome finds an error, or a picture of the slide is gone. |
| `unchecked` | soft | Chrome cannot check the slide. |
| `no_verdict` | soft | No verdict for this version. |
| `findings` | soft | The verdict has a `fix` or an `ask` finding. |
| `writing` | fixed | A run of the writers is in progress. |

The other codes hold a task of a run. See [orchestration](orchestration.md#runs-and-tasks).

The id of a hold includes the version of the slide. Thus an override ends when the slide changes.

A deck from before the reviewer has no verdicts. The user can open it, then review it or override its holds.

## Publish

```mermaid
sequenceDiagram
    participant U as User
    participant A as HTTP API
    participant F as Project files
    U->>A: GET holds
    A-->>U: revision 7 and its holds
    U->>A: publish revision 7
    A->>A: refuse if the deck changed or a hold is open
    A->>F: write published.json
    opt the write fails
        A->>F: read published.json back
    end
    A-->>U: the publication
```

- A **publication** is one full page of the deck, with its pictures, in `published.json`. A later edit of the deck does not change it.
- A project has one publication. A new one takes its place.
- A publish of the revision that is already published returns it. Nothing is written again.
- When the write fails, the server reads the file. It does not send the write again.
- `GET …/publication/html` opens the page. With `download=true`, the browser saves it.

## Limits against the requirements

| Requirement | What the code does | Why |
|---|---|---|
| Section 3: tables `verdict`, `hold` and `approval` | Verdicts and overrides are in `reviews.json`, the publication in `published.json`. | They belong to the project, and they are deleted with it. A hold follows from the deck. The publication holds the approved revision. |
| FR-22: the message has only the changed HTML and the open findings | It also has the new picture. | The reviewer cannot judge the layout without it. |
| FR-22: a session | The conversation is not stored. A later write starts a new one, which gets everything. | No reader needs it. |
