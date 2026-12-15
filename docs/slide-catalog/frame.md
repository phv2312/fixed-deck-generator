# frame

[← All families](README.md)

the slides that open, divide and close a deck. They carry no takeaway banner.

| slide | preview & description | parameters |
|---|---|---|
| `cover` | <a href="images/frame/cover.png"><img src="images/frame/cover.png" alt="cover slide preview" width="480" loading="lazy"></a><br>Use this slide first. It shows the deck title, a one-line subtitle and a byline on a dark background. Use it once. | `title` (string, required): The deck title. Name the question or the claim of the whole deck.<br>`subtitle` (string | None, optional, default: null): One line that says what the deck shows or decides.<br>`byline` (string | None, optional, default: null): Author, team or date, shown small at the foot. |
| `chapter` | <a href="images/frame/chapter.png"><img src="images/frame/chapter.png" alt="chapter slide preview" width="480" loading="lazy"></a><br>Use this slide to open a part of the deck, or as the agenda. It shows a large title, an optional chapter number and up to 6 questions that the part answers. | `title` (string, required): Name of the chapter, or 'Agenda' for the agenda slide.<br>`number` (string | None, optional, default: null): Chapter number, such as '2'. Leave it out for an agenda.<br>`items` (list[string], optional, default: []): The questions or topics of this chapter, up to 6. With no number they form the agenda of the deck. |
| `closing` | <a href="images/frame/closing.png"><img src="images/frame/closing.png" alt="closing slide preview" width="480" loading="lazy"></a><br>Use this slide last. It shows the decision or action that the deck asks for and 1 to 4 next steps on a dark background. | `title` (string, required): The one thing the audience should do or decide next.<br>`points` (list[string], required): Next steps or decisions. Each names an action and, if known, an owner.<br>`contact` (string | None, optional, default: null): Where to ask questions, such as a channel or an address. |
