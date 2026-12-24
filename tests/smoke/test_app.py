from unittest.mock import create_autospec

import pytest

from decks.agents.deck.factories import build_writer_agent
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.checker import SlideChecker
from decks.agents.deck.services.writing import SlideWriting
from decks.container import Container
from decks.settings import Settings
from tests.api import chat, running_app, writers_done
from tests.smoke.scripted import ScriptedModel, tool_call

SECTION = '<section class="slide"><div class="t">Hello</div><div class="take">K</div></section>'


async def test_the_claude_backend_builds_every_agent(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECKS_AGENT_BACKEND", "claude")
    async with Container(Settings(_env_file=None)) as container:
        assert container.runner
        assert container.element_ai
        assert container.image_describer


async def test_a_deck_goes_from_chat_to_slides(settings: Settings) -> None:
    slide = {"purpose": "open", "title": "Hello", "content": {"summary": "A greeting."}}
    model = ScriptedModel(
        [
            tool_call(
                "set_meta",
                {"keys": ["audience", "slide_count", "theme"], "values": ["team", "1", "green"]},
            ),
            tool_call("add_plan_slides", {"slides": [slide]}),
            "The plan is ready.",
            tool_call("delegate_task", {"agent_name": "slide-writer", "task": "Write slide p1."}),
            "Writing.",
        ]
    )
    writer = ScriptedModel([tool_call("save_slide", {"slide_id": "p1", "html": SECTION})])
    checker = create_autospec(SlideChecker, instance=True)
    checker.check_all.side_effect = lambda slides, theme: [[] for _ in slides]

    async with running_app(settings) as (app, client):
        vars(app.state.container).update(
            model=model,
            checker=checker,
            writer_agent=build_writer_agent(
                writer, SlideWriting(None, DeckPrompts()), attempts=1, concurrency=1
            ),
        )
        created = await client.post("/api/v1/projects", json={"name": "Smoke"})
        project = f"/api/v1/projects/{created.json()['id']}"

        await chat(client, project, "A one slide deck for my team.")
        assert (await client.post(f"{project}/plan/approve")).status_code == 200
        await chat(client, project, "Build it.")
        await writers_done(client, project, timeout=10)

        slides = (await client.get(f"{project}/run")).json()["slides"]

    assert len(slides) == 1
    assert "Hello" in slides[0]["html"]
    model.assert_complete()
    writer.assert_complete()
