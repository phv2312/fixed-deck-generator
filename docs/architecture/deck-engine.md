[← Architecture](README.md)

# Deck engine

The deck engine turns a description of slides into an HTML page. It uses no LLM, so the same input always gives the same slides.

## How it works

An author, usually the [deck agent](agent-layer.md), does not draw. It only gives the content of each slide in a **slide spec**, for example a title and the rows of a table. The `type` field of the spec names the **kind** of the slide.

Each kind has one **builder**. The builder places the content on a 1280 by 720 canvas as **elements** with fixed coordinates. A **renderer** then draws the elements.

`build_deck` finds the builder of each slide spec in the **registry**, by its `type`.

```mermaid
flowchart LR
    Spec[DeckSpec] --> Build[build_deck]
    Registry[Registry of builders] --> Build
    Build --> Deck[Deck of elements]
    Deck --> Renderer[HtmlRenderer]
    Renderer --> HTML[HTML file]
```

The `Deck` is the middle form. An editor can change one element in it without a new build.

## Words

| Word | Meaning |
|---|---|
| `DeckSpec` | A theme and a list of slide specs. |
| Slide spec | The content of one slide. Each kind has its own model. |
| Builder | The class that turns one slide spec into elements. |
| Element | One object on a slide: text, shape, line, polygon, image, table, chart, or group. |
| `Deck` | The built slides and the theme. |

## Builders

The builders are in five families: `frame` (cover, chapter, closing), `argument` (claim, cards, compare, decision, code), `data` (chart, table), `diagram` (flow, funnel, matrix, breakdown) and `pictures` (figure). A kind that carries a point inherits `FramedSlide` from `decks/builders/slides.py`: it adds the title, the takeaway banner and, with `SourcedSlide`, the source line. The [slide catalog](../slide-catalog/README.md) lists each kind. To add a kind, follow [builder authoring](../builder-authoring.md).

The LLM reads the `Field(description=...)` of each spec field as its instructions. Thus each field needs one.

Each kind also has a sample slide. `TemplateLibrary` builds these samples, and a user can add one to a deck.

## Render

Each output format is a subclass of `DeckRenderer`. HTML is the only format now. To add one, for example PPTX, make a new subclass in its own package under `decks/render/`. Do not put HTML code in the base class.

- A `Chart` element stores only its box and its data. The renderer draws the parts each time.
- A `Table` is one element, not one text for each cell. Thus a user can select it and change its rows.
- Each element in the HTML has `data-element-id`. An editor uses it to match the page to the model.
- A project picture has the `src` `assets/<id>.<ext>`. The caller gives its bytes to the renderer as a `data:` URI.
- Set `read_files=False` on `HtmlRenderer` when the `src` of a picture is not trusted.

## Where to look

| Part | Code in `decks/` |
|---|---|
| Spec union and `DeckSpec` | `builders/deck_spec.py` |
| Builders, by family and kind | `builders/<family>/<kind>/` |
| Registry and `build_deck` | `builders/__init__.py` |
| Sample slides | `builders/templates.py` |
| Elements, `Deck`, themes | `models/` |
| Design tokens | `design.py` |
| Text size estimate | `text_metrics.py` |
| Table sizing | `table_layout.py` |
| HTML renderer and its templates | `render/htmldoc/` |

## Rules that must stay true

| Rule | Reason |
|---|---|
| A builder uses no LLM and does not change its spec. | The same input gives the same slide. |
| Use a type role (`TYPE["body"]`), not a font size number. | The slides look the same. |
| Use a theme token (`primary`, `accent`), not a color value. | Each theme works on each slide. |
| Estimate text size only with `TextMetrics`. | The builders, the checker, and the fitter must agree on when a text overflows. |
| Size a table only with `TableLayout`. | A table looks the same, whether a builder, a user, or an agent changes it. |
| In an HTML template, use the `esc` filter on each text and the `g` filter on each number. | The templates do not escape by default. |

The checker finds layout errors, and the fitter makes a text smaller until it fits. Both are part of [deck generation](deck-generation.md).

`TextMetrics` is an estimate, not a browser layout. Check a layout change in a browser.
