"""Edit single elements of a slide by code: text, style, table and chart. No model call.

    uv run python -m examples.edit_element

``DeckEditor`` is the service behind the edit tools of the agents and behind the editor API.
Every call saves the deck with a new revision and returns the layout issues of the element.
"""

import asyncio

from decks.agents.services.deck_editor import DeckEditor
from decks.agents.services.models import StylePatch
from decks.container import Container
from decks.models.chart import ChartSpec
from decks.models.elements import Chart
from examples._common import export_html, fresh_project, make_settings, seed_offline_deck


async def main() -> None:
    async with Container(make_settings(needs_model=False)) as container:
        repos = await fresh_project(container)
        await seed_offline_deck(repos)
        editor = DeckEditor(repos.plan, repos.deck)

        # Find the elements first: the ids come from the template.
        title = next(e for e in (await editor.read_slide("p2")).elements if e.type == "text")
        print("p2 first text:", title.id)

        # 1. text. The font shrinks when the new text does not fit the box.
        change = await editor.set_text("p2", title.id, "Revenue grew 42% in 2025")
        print("set_text      ->", change.fit, [i.code for i in change.issues])

        # 2. style of a text element
        change = await editor.update_element("p2", title.id, StylePatch(bold=True, color="primary"))
        print("update_element ->", change.element.id)

        # 3. table: replace a cell, add a row
        table = next(e for e in (await editor.read_slide("p3")).elements if e.type == "table")
        rows = (await editor.read_table("p3", table.id)).rows
        await editor.update_cell("p3", table.id, row=1, col=0, text="Edited cell")
        # A new row needs one cell for each column.
        await editor.insert_row("p3", table.id, index=2, cells=[f"New {c}" for c in rows[0]])
        print("table rows    ->", (await editor.read_table("p3", table.id)).rows)

        # 4. chart. The templates draw charts with shapes, so add a native chart element first.
        deck = await repos.deck.get()
        spec = ChartSpec(type="column", categories=["Q1", "Q2", "Q3"], series=[2.1, 2.8, 3.4])
        chart = Chart(id="chart1", x=64, y=200, w=640, h=400, spec=spec)
        await repos.deck.commit(deck.with_slide(3, deck.slides[3].appended(chart)))

        print("chart before  ->", (await editor.read_chart("p4", "chart1")).type)
        await editor.set_chart("p4", "chart1", spec.model_copy(update={"type": "line"}))
        print("chart after   ->", (await editor.read_chart("p4", "chart1")).type)

        print("html:", await export_html(repos, "edit_element"))


if __name__ == "__main__":
    asyncio.run(main())
