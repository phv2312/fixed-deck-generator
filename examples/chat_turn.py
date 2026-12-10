"""Talk to the agents like the chat API does, and print the stream of events.

    uv run python -m examples.chat_turn "Make a 5 slide deck about our 2025 results"

``ProjectRunner`` picks the agent from the phase of the project: the interview agent until the
plan is approved, then the deck agent. Run it again with the next message to continue the chat:
the history is stored in the project. Needs the AZURE_OPENAI_* variables.
"""

import asyncio
import sys

from decks.agents.context import ProjectContext
from decks.container import Container
from examples._common import OUT, PROJECT_ID, export_html, make_settings


async def main(message: str) -> None:
    async with Container(make_settings(needs_model=True)) as container:
        ids = await container.repositories.ids()
        if PROJECT_ID in ids:
            repos = await container.repositories.for_project(PROJECT_ID)
        else:
            repos = await container.repositories.create(PROJECT_ID, "Chat example")

        ctx = ProjectContext.create(repos, run_config=container.run_config)
        async for event in await container.runner.start(message, ctx):
            match event.type:
                case "token":
                    print(event.text, end="", flush=True)
                case "tool_started" | "tool_finished" | "question" | "plan_updated" | "error":
                    print(f"\n[{event.type}] {event}")
                case "deck_progress" | "deck_ready" | "run_started":
                    print(f"\n[{event.type}] {event}")
        print()

        phase = (await repos.plan.get()).phase(await repos.project.phase())
        print("phase:", phase)
        if await repos.deck.find() is not None:
            print("html:", await export_html(repos, "chat_turn"))
        print("project folder:", OUT / "projects" / PROJECT_ID)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit('usage: python -m examples.chat_turn "<message>"')
    asyncio.run(main(sys.argv[1]))
