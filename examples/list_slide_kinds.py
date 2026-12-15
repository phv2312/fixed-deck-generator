"""List the slide kinds and the slide templates, and render a template in every theme. No model.

    uv run python -m examples.list_slide_kinds

The catalog is what the agents may choose from. A template is a ready slide for the editor.
"""

from decks.agents.catalog import SlideCatalog
from decks.builders.templates import TemplateLibrary
from decks.models.theme import THEMES
from decks.render.htmldoc.services import HtmlRenderer
from examples._common import OUT


def main() -> None:
    print(SlideCatalog().prompt)

    library = TemplateLibrary()
    print(f"\n{len(library.all())} templates")

    # One page for each theme: the same template, rendered with each palette.
    OUT.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        deck = library.preview("decision", theme)
        path = OUT / f"template_decision_{theme}.html"
        path.write_text(HtmlRenderer(deck).document(), encoding="utf-8")
        print("html:", path)


if __name__ == "__main__":
    main()
