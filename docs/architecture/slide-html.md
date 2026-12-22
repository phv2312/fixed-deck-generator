[← Architecture](README.md)

# Slide HTML

A slide is one HTML element: `<section class="slide">`. The package `decks/slides/` measures it and shows it. It uses no LLM, so the same input always gives the same result.

## How it works

The model writes only the section. The stylesheet, the theme variables and the page number are not in the section. A **page** adds them. Thus a theme change does not change the HTML of any slide.

`deck.json` holds the section of each slide. Nothing else of the page is saved.

```mermaid
flowchart LR
    Section[Section of a slide] --> Pages[DeckPages]
    Theme[Theme palette] --> Pages
    Css[base.css] --> Pages
    Assets[Project pictures] --> Pages
    Pages --> Page[Full HTML page]
```

`DeckPages` also replaces each `assets/<name>` picture source with a data URI. The page is then self-contained.

## The parts

| Class | Job | Code in `decks/slides/` |
|---|---|---|
| `SlideHtml` | Holds one section. Cuts it from a model reply. | `models.py` |
| `Issue` | One problem: `code`, `message`, `severity` (`error` or `warning`). | `models.py` |
| `LayoutMeasurer` | Lays slides out in Chrome and reports the layout problems. | `measure.py` |
| `SlideRenderer` | Makes a 1280 by 720 PNG of one slide. | `render.py` |
| `DeckPages` | Makes the full page from sections and a theme. | `pages.py` |
| `SlideChecker` | Runs the measure. It is in `decks/agents/deck/services/checker.py`. | `../agents/deck/services/checker.py` |
| `Chrome` | Starts headless Chrome. Finds it with `CHROME_PATH` or on the system. | `chrome.py` |

## The contract

The writer prompt (`decks/agents/deck/templates/slide_writer.j2`) tells the model these rules. The last column shows what enforces each rule. A rule marked *prompt* has no code that checks it.

| Rule | Detail | Enforced by |
|---|---|---|
| Root | Exactly one `<section>`, with the class `slide`. `slide tint` is a cover. `slide dark` is a closing. | `SlideHtml.parse` |
| Canvas | 1280 by 720 px. Boxes use class `abs` and `left`, `top`, `width`, `height` in `style`. A box must stay inside the canvas. | Chrome measure |
| Zones | The title is `<div class="t">`. The takeaway bar is `<div class="take">`. Nothing else may enter the takeaway zone. | Chrome measure (zone) |
| Frame | A slide that is not `tint` or `dark` needs a title and a takeaway. A `tint` or `dark` slide has no takeaway. | Prompt |
| Colors | Only `var(--token)`. No hex, `rgb()` or `hsl()`. | Prompt |
| Text | Each text is an HTML element. No `<text>` or `<tspan>` inside `<svg>`. The smallest font is 12 px. | Chrome measure (font size only) |
| Tables | A real `<table class="k">`. | Prompt |
| Forbidden | `script`, `style`, `link`, `meta`, `iframe`, `object`, `embed`, `form`, `input`, `button`, `foreignObject`, event attributes, external URLs. | Prompt |
| Pictures | `<img src="assets/<file>">` shows only a picture of the project. | Prompt, and the picture check of the writer |
| Ids | An `id` is unique in the slide. | Prompt |
| Arrows | One `<path>` for each arrow that has a marker. | Prompt |

The layout checks are in `decks/slides/templates/measure.js.j2`: the canvas, the takeaway zone, the font size, and overlaps. An `<svg>` is in the takeaway zone when a shape that it draws is in it, not its box.

## The checks

```mermaid
flowchart TD
    Reply[Model reply] --> Parse{Has a section?}
    Parse -->|no| Fail[Issue: root]
    Parse -->|yes| Chrome[LayoutMeasurer]
    Chrome --> Err2{Error?}
    Err2 -->|yes| Back[Issues go back to the writer]
    Err2 -->|no| Reviewer[SlideReviewer]
    Reviewer --> Done[Slide is accepted]
```

A step runs only when the earlier steps found no error. `SlideChecker` (`decks/agents/deck/services/checker.py`) runs the measure.

## Rules that must stay true

| Rule | Reason |
|---|---|
| `deck.json` never holds a page number or a data URI. | The page adds them. |
| A slide is untrusted HTML. No code filters a script, an event attribute or an outside URL on a write. | The editor `iframe` has no scripts, but an outside URL still loads there. The Chrome of the server opens each slide to measure and render it. That Chrome resolves no host and sends no direct UDP. The Content Security Policy of the page runs only the script of the server and loads only inline styles and data URIs, so a slide reaches no network and no local file. The page renames a `<meta>` tag of a slide to `<x-meta>`, which does nothing, because a refresh tag leaves the page and the policy does not stop it. |
| `decks/slides/` does not import the API or the agents. | The package stays deterministic and easy to test. |
| Chrome is a required dependency of the generation. | The measure and the reviewer cannot run without it. |
