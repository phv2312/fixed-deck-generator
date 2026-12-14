"""Edit one element with an instruction in plain words. It calls the model.

    uv run python -m examples.edit_element_with_ai

``ElementAiEditor`` picks an agent for the element: a table, a chart, or a picture that the
visual agent made. The agent may change that element only. The slide checker then runs, and the
agent gets a few rounds to fix the layout errors that its edit brought.
Needs the AZURE_OPENAI_* variables.
"""

import asyncio

from decks.agents.services.deck_editor import DeckEditor
from decks.agents.usage import UsageMeter
from decks.container import Container
from examples._common import export_html, fresh_project, make_settings, seed_offline_deck


async def main() -> None:
    async with Container(make_settings(needs_model=True)) as container:
        repos = await fresh_project(container)
        await seed_offline_deck(repos)
        editor = DeckEditor(repos.plan, repos.deck)
        table = next(e for e in (await editor.read_slide("p3")).elements if e.type == "table")
        print("before:", (await editor.read_table("p3", table.id)).rows)

        meter = UsageMeter()
        reply = await container.element_ai.edit(
            repos.plan,
            repos.deck,
            repos.assets,
            "p3",
            table.id,
            "Add a last column named Owner. Give each row a plausible team name.",
            meter,
        )

        print("agent says:", reply)
        print("tokens:", meter.total.total)
        print("after: ", (await editor.read_table("p3", table.id)).rows)
        print("html:", await export_html(repos, "edit_element_with_ai"))


if __name__ == "__main__":
    asyncio.run(main())
