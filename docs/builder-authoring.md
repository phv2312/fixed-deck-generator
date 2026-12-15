# Builder authoring

One class renders each slide type. The class inherits `BaseBuilder` from `decks/builders/base.py`. The class owns the registry key, the description for the LLM, the spec model that it uses, and the rendering logic.

## Contract

```python
from decks.builders.base import BaseBuilder
from decks.builders.diagram.flow.spec import FlowSlide
from decks.models.elements import Element


class FlowBuilder(BaseBuilder[FlowSlide]):
    """Render 3 to 6 ordered steps as cards joined by arrows."""

    TYPE = "flow"
    DESCRIPTION = "Use for a process of 3 to 6 ordered steps."
    SPEC = FlowSlide

    def build(self, spec: FlowSlide) -> list[Element]: ...
```

- `TYPE` is the slide key in `DeckSpec` and in the registry. It must be unique.
- `DESCRIPTION` tells a human or a model when to use this slide.
- `SPEC` is the pydantic model that validates the deck JSON.
- `build` returns positioned elements. It must not change the spec.
- `builder_schema()` returns the description and the spec JSON schema.
- Use absolute imports (`from decks.builders.base import ...`) or one-dot imports (`from .base import ...`). Ruff `TID252` and the contract test ban parent-relative imports (`from ..` / `from ...`).
- Add a `Field(description=...)` to each field of each spec model. Thus an LLM can generate correct parameters. The contract test examines nested schemas and fails on a field without a description.

## One point for each slide

A kind that carries a point (every kind except `cover`, `chapter` and `closing`) inherits its spec from `FramedSlide` in `decks/builders/slides.py`. It then has a required `title` and a required `takeaway`, and `self.frame()` returns the title and the takeaway banner. A kind that shows numbers inherits `SourcedSlide`, which also requires a `source` (a real origin, or the word "Illustrative"). The body of the kind fits `BODY_TOP` to `BODY_BOTTOM` (`BODY_H` high) in `decks/design.py`. `tests/agents/test_catalog.py` checks these rules for every kind.

## Folder layout

Each kind has one folder. The folder name is the `TYPE` of the builder.

```text
decks/builders/<family>/
    __init__.py       # FAMILY and BUILDERS
    exceptions.py     # validation errors of the specs in this family, if any
    shared.py         # types that two or more specs of this family use, if any
    <kind>/
        __init__.py   # empty
        spec.py       # the spec model and its nested models
        builder.py    # the builder class
        sample.json   # the sample slide
```

A spec error inherits `ModelError` from `decks/models/exceptions.py`. A type or an error that `decks/models/` also uses stays in `decks/models/`. `decks/models/` must not import `decks/builders/`. `lint-imports` checks this.

## Adding a builder

1. Create the folder `decks/builders/<family>/<kind>/` with an empty `__init__.py`.
2. Add the spec model in `spec.py` and the builder class in `builder.py`.
3. Add the spec model to the `SlideSpec` union in `decks/builders/deck_spec.py`.
4. Export the class from the family package:

   ```python
   BUILDERS: list[type[BaseBuilder]] = [FlowBuilder, ...]
   ```

   The root registry in `decks/builders/__init__.py` finds the classes through the `BUILDERS` list of each family.
5. Add the sample slide of the kind. See [Sample slide](#sample-slide).
6. Run the verification commands below.

## Sample slide

Each kind needs at least one sample in `decks/builders/<family>/<kind>/sample.json`. A variant is `sample.<variant>.json` in the same folder. The template library shows these samples, and a user adds them to a deck.

```json
{"title": "Table", "description": "Compare options across several attributes.", "spec": {"type": "table", "...": "..."}}
```

- `title` and `description` are the English text of the library card.
- `spec` is a spec of the builder.
- Use neutral, invented content that reads as an example. Use `example.com` for an address. Use no real company or person.
- A picture is a small `data:image` URI. Do not point at a file or at `assets/`.

`tests/builders/test_templates.py` fails for a kind without a sample, and for a sample with a layout error.

## Design tokens

Import design values from `decks.design`. Do not write bare numbers for these values in a builder.

| Value | Token |
|---|---|
| Font size | `TYPE["body"]`, `TYPE["h3"]`, and the other roles |
| Corner radius | `RADIUS["md"]`, `RADIUS["pill"]` |
| Spacing between items | `GUTTER` for column and card gaps. `SPACE[...]` for other gaps. |
| Slide margin | `MARGIN`. Cover layouts use `MARGIN_WIDE`. |
| First y of the title area / body content | `CONTENT_TOP` / `BODY_TOP` |
| Foot banner y | `BANNER_Y` |
| Line width | `RULE["hair"]`, `RULE["thin"]`, `RULE["thick"]` |
| Status colours | `GREEN`, `AMBER`, `RED`, `GREY`, `TREND_ARROWS` |

A number that belongs to one slide kind can stay in the builder. Examples are the matrix plot box and the width of the funnel. Add a token to `decks/design.py` when two builders need the same value.

## Story and layout helpers

- The shared primitives (`title_el`, `bullets`, `banner`, ...) are in `decks/builders/common.py`. Do not put feature logic in this module.
- Chart drawing is in `decks/builders/charts/renderer.py` (`ChartRenderer`). Use `render()` for the standard layout. Use `draw(x, y, w, h)` to scale the chart into a box.
- Text fitting for full-bleed layouts uses `TextMetrics.fit_font_size` in `decks/text_metrics.py`. Pass `snap=True` to get a size on the type scale.

## The slide catalog

`docs/slide-catalog/` is generated. After you add or change a kind, run `uv run python -m examples.build_slide_catalog`. It needs Chrome for the previews. Do not edit the pages by hand.

## Verification

```bash
uv run ruff check
uv run ruff format --check
uv run ty check
uv run lint-imports
uv run pytest
```
