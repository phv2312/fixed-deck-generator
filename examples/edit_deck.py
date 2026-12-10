"""Edit the structure of a deck: add a slide from a template, and remove a slide. No model call.

    uv run python -m examples.edit_deck

``SlideOps`` keeps the plan and the deck in step, and restores both when a step fails.
"""

import asyncio

from decks.agents.catalog import SlideCatalog
from decks.agents.interview.services.variety import VarietyPolicy
from decks.agents.services.slide_ops import NewSlide, SlideOps
from decks.builders.templates import TemplateLibrary
from decks.container import Container
from examples._common import export_html, fresh_project, make_settings, seed_offline_deck


async def main() -> None:
    async with Container(make_settings(needs_model=False)) as container:
        repos = await fresh_project(container)
        await seed_offline_deck(repos)

        library = TemplateLibrary()
        print("templates:", ", ".join(t.id for t in library.all()))
        ops = SlideOps(repos.plan, repos.deck, VarietyPolicy(SlideCatalog()), library)

        added = await ops.add(NewSlide(template_id="keyfigures", after_id="p2"))
        print("added", added.slide_id, "->", added.slide_ids, "rev", added.revision)
        print("variety advice:", added.variety)

        removed = await ops.remove("p3")
        print("removed", removed.slide_id, "->", removed.slide_ids, "rev", removed.revision)

        plan = await repos.plan.get()
        print("plan slides:", [(s.id, s.title) for s in plan.slides])
        print("html:", await export_html(repos, "edit_deck"))


if __name__ == "__main__":
    asyncio.run(main())
