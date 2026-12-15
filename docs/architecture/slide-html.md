[← Architecture](README.md)

# Slide HTML

A slide is one HTML element: `<section class="slide">`. The package `decks/slides/` checks it, measures it and shows it. It uses no LLM, so the same input always gives the same result.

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
| `SlideValidator` | The static rules. They need no browser. | `validator.py` |
| `LayoutMeasurer` | Lays slides out in Chrome and reports what the static rules cannot see. | `measure.py` |
| `SlideRenderer` | Makes a 1280 by 720 PNG of one slide. | `render.py` |
| `DeckPages` | Makes the full page from sections and a theme. | `pages.py` |
| `SlideChecker` | Joins the static rules and the measure. It is in `decks/agents/deck/services/checker.py`. | `../agents/deck/services/checker.py` |
| `Chrome` | Starts headless Chrome. Finds it with `CHROME_PATH` or on the system. | `chrome.py` |

## The contract

The writer prompt (`decks/agents/deck/templates/slide_writer.j2`) tells the model these rules. `SlideValidator` and `LayoutMeasurer` enforce them.

| Rule | Detail |
|---|---|
| Root | Exactly one `<section>`, with the class `slide`. `slide tint` is a cover. `slide dark` is a closing. |
| Canvas | 1280 by 720 px. Boxes use class `abs` and `left`, `top`, `width`, `height` in `style`. A box must stay inside the canvas. |
| Zones | The title is `<div class="t">`. The takeaway bar is `<div class="take">`. Nothing else may enter the takeaway zone. |
| Frame | A slide that is not `tint` or `dark` needs a title and a takeaway. A `tint` or `dark` slide has no takeaway. |
| Colors | Only `var(--token)`. No hex, `rgb()` or `hsl()`. |
| Text | Each text is an HTML element. No `<text>` or `<tspan>` inside `<svg>`. The smallest font is 12 px. |
| Tables | A real `<table class="k">`. |
| Forbidden | `script`, `style`, `link`, `meta`, `iframe`, `object`, `embed`, `form`, `input`, `button`, `foreignObject`, event attributes, external URLs. |
| Pictures | `<img src="assets/<file>">` shows only a picture of the project. |
| Ids | An `id` is unique in the slide. |
| Arrows | One `<path>` for each arrow that has a marker. |

The full list, with the codes, is in `decks/slides/validator.py`. The layout checks are in `decks/slides/templates/measure.js.j2`.

## The checks

```mermaid
flowchart TD
    Reply[Model reply] --> Parse{Has a section?}
    Parse -->|no| Fail[Issue: root]
    Parse -->|yes| Static[SlideValidator]
    Static --> Err{Error?}
    Err -->|yes| Back[Issues go back to the writer]
    Err -->|no| Chrome[LayoutMeasurer]
    Chrome --> Err2{Error?}
    Err2 -->|yes| Back
    Err2 -->|no| Critic[SlideCritic]
    Critic --> Done[Slide is accepted]
```

A step runs only when the earlier steps found no error. The cheap steps come first. `SlideChecker` (`decks/agents/deck/services/checker.py`) joins the static rules and the measure.

## Rules that must stay true

| Rule | Reason |
|---|---|
| Each path that writes a slide runs `SlideValidator`: the writer, the AI edit of an element, and the `PUT` of a slide. | A slide with a script or an outside URL must never reach a page. |
| `deck.json` never holds a page number or a data URI. | The page adds them. |
| `decks/slides/` does not import the API or the agents. | The package stays deterministic and easy to test. |
| Chrome is a required dependency of the generation. | The measure and the critic cannot run without it. |
