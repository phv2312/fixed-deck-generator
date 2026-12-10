"""Rebuild one slide of a deck with an instruction. It calls the model once.

    uv run python -m examples.rebuild_one_slide

This is what the ``fix_slide`` tool of the deck agent does. The other slides do not change.
Needs the AZURE_OPENAI_* variables.
"""

import asyncio

from decks.agents.context import ProjectContext
from decks.agents.deck.services.generator import DeckGenerator
from decks.container import Container
from examples._common import export_html, fresh_project, make_settings, seed_offline_deck, texts


async def main() -> None:
    async with Container(make_settings(needs_model=True)) as container:
        repos = await fresh_project(container)
        await seed_offline_deck(repos)  # a deck of templates, so the build needs no model call
        before = texts(await repos.deck.get())

        ctx = ProjectContext.create(repos, run_config=container.run_config)
        generator = DeckGenerator.from_context(ctx)
        issues = await generator.fix_slide(
            await repos.plan.get(), "p2", "Make the three bullet points shorter."
        )

        after = texts(await repos.deck.get())
        for slide_id, lines in after.items():
            print(slide_id, "same" if before[slide_id] == lines else "CHANGED", lines)
        print("remaining issues:", [f"{i.code} {i.message}" for i in issues])
        print("html:", await export_html(repos, "rebuild_one_slide"))


if __name__ == "__main__":
    asyncio.run(main())
