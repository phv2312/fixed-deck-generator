"""Build a whole deck from an approved plan. It calls the model, one call for each slide.

    uv run python -m examples.build_deck_from_plan

Needs the AZURE_OPENAI_* variables (see .env.example).
"""

import asyncio

from decks.agents.context import ProjectContext
from decks.agents.deck.services.generator import DeckGenerator
from decks.container import Container
from examples._common import export_html, fresh_project, make_settings, sample_plan, texts


async def main() -> None:
    async with Container(make_settings(needs_model=True)) as container:
        repos = await fresh_project(container)
        await repos.plan.save(sample_plan())

        # The context holds what the services of one project share: repos, events, catalog.
        ctx = ProjectContext.create(repos, run_config=container.run_config)
        generator = DeckGenerator.from_context(ctx)
        report = await generator.generate(await repos.plan.get())

        print(f"built={report.built} failed={report.failed} revision={report.revision}")
        for warning in report.warnings:
            print("warning:", warning)
        for issue in report.issues:
            print(f"issue: {issue.severity} {issue.code} {issue.element_id} {issue.message}")
        for slide_id, lines in texts(await repos.deck.get()).items():
            print(slide_id, lines)
        print("html:", await export_html(repos, "build_deck_from_plan"))


if __name__ == "__main__":
    asyncio.run(main())
