"""Use the visual agent: it draws a diagram as an SVG, checks it, and saves SVG and PNG.

    uv run python -m examples.visual_agent

The picture is rendered by Chrome (set CHROME_PATH when Chrome is not at the usual path). The
result is saved as ``assets/v1.*`` in the project and shown on a ``figure`` slide.
Needs the AZURE_OPENAI_* variables.
"""

import asyncio

from agents import Runner

from decks.agents.context import ProjectContext
from decks.agents.tool_outputs import parse_output
from decks.agents.visual.factories import VISUAL_MAX_TURNS, build_visual_agent
from decks.container import Container
from decks.visuals.models import VisualRequest, VisualResult
from decks.visuals.prompts import VisualPromptBuilder
from examples._common import export_html, fresh_project, make_settings, seed_picture_deck


async def main() -> None:
    async with Container(make_settings(needs_model=True)) as container:
        repos = await fresh_project(container)
        ctx = ProjectContext.create(repos, run_config=container.run_config)
        if not ctx.visuals.available:
            raise SystemExit("Chrome is not installed: the visual agent cannot render.")

        # The theme comes from the plan, so the plan must exist before the agent saves a picture.
        await seed_picture_deck(repos, "assets/none.png", "placeholder")

        prompts = VisualPromptBuilder()
        request = VisualRequest(
            brief="Show how a request flows through our system, from the user to the database.",
            stages=["Browser", "API", "Agent", "Database"],
        )
        result = await Runner.run(
            build_visual_agent("diagram", prompts),
            prompts.request(request),
            context=ctx,
            run_config=container.run_config,
            max_turns=VISUAL_MAX_TURNS,
        )

        # The agent stops when `save_visual` succeeds, and its output is the saved result.
        visual = parse_output(result.final_output, VisualResult)
        if visual is None or not visual.ok or visual.path is None:
            raise SystemExit(f"The visual agent failed: {result.final_output}")
        print("saved:", visual.path, "|", visual.alt)
        for warning in visual.warnings:
            print("warning:", warning)

        await seed_picture_deck(repos, visual.path, "How a request flows")
        print("html:", await export_html(repos, "visual_agent"))


if __name__ == "__main__":
    asyncio.run(main())
