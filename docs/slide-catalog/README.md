# Slide catalog

A generator makes these pages from the builder registry. Each family page shows its slides with a preview, the LLM-facing description, and the parameters that an LLM must supply.

Do not edit these pages. Change the builder or the spec model, then run `uv run python -m examples.build_slide_catalog`.

| family | description | slides |
|---|---|---:|
| [frame](frame.md) | the slides that open, divide and close a deck. They carry no takeaway banner. | 3 |
| [argument](argument.md) | slides that make a claim, set options side by side or show a piece of code. | 5 |
| [data](data.md) | slides built around a table or a chart. The source of the numbers is required. | 2 |
| [diagram](diagram.md) | slides drawn from structure: a flow, a matrix, a funnel, a breakdown. | 4 |
| [pictures](pictures.md) | a slide around one picture, such as an architecture diagram or a mockup. | 1 |
