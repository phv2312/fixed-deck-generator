[← Architecture](README.md)

# Visual agent

The interview agent can call `create_diagram` or `create_mockup`. They are for ideas that have a place or a path: an architecture, a network, the route of one request, a split of traffic, a failure, or a screen. A plain sequence, a matrix, a funnel and a breakdown are slide kinds with builders, because a builder is deterministic, editable and always in the theme. `VarietyPolicy` asks for one picture slide in every three slides (`SLIDES_PER_PICTURE`) when Chrome is available. Each tool is a visual agent made with `Agent.as_tool()`. It has no chat history.

1. The visual agent writes SVG. It uses theme token classes such as `fill-accent`.
2. `SvgChecker` checks the SVG.
3. `Rasterizer` builds the measuring page from `decks/visuals/templates/page.html.j2`, through `PageTemplates` in `decks/visuals/pages.py`. It measures the page in headless Chrome and renders a PNG.
4. `VisualService` stores `v<n>.svg`, `v<n>.png` and `v<n>.json` in the `assets/` folder of the project. The manifest has `parent`, the id of the picture that an AI edit of an image made this one from. See "Edit one element with AI" in [agent-layer.md](./agent-layer.md).
5. The interview agent puts the PNG path in `content.image` of a `figure` slide.

The picture size is `PICTURE_SIZE` in `decks/visuals/models.py`. It is the body of a `figure` slide: the content width, and the body height minus the caption (`FIGURE_H` in `decks/design.py`). The request can name a `focus`: the one box or step that the picture draws in the accent colour. `decks/visuals/guidelines/diagram.md.j2` asks for zones, numbered steps and metrics on the arrows.

At generation, `VisualService.sync` renders again each PNG whose theme differs from the plan theme. This step needs no LLM call.

A chart is never drawn. Data goes to the `chart` kind.

Chrome or Chromium must be installed. Without it, the visual tools are hidden from the agent.
