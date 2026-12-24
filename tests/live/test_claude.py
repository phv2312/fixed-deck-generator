"""Real calls to Claude: they use the quota of the subscription. Run: uv run pytest -m live."""

from pathlib import Path

import pytest

from decks.settings import AgentBackend, Settings
from decks.slides.chrome import Chrome
from decks.slides.models import SlideHtml
from tests.api import chat, running_app, writers_done

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(Chrome.find() is None, reason="Chrome is not installed"),
]


async def test_claude_plans_builds_and_edits_a_deck(tmp_path: Path) -> None:
    settings = Settings(agent_backend=AgentBackend.CLAUDE, projects_root=tmp_path)

    async with running_app(settings) as (app, client):
        created = await client.post("/api/v1/projects", json={"name": "Live"})
        project = f"/api/v1/projects/{created.json()['id']}"

        await chat(
            client,
            project,
            "Plan a deck of exactly 2 slides about unit tests and integration tests, for "
            "engineers, theme green. Do not ask questions: write the whole plan now.",
        )
        plan = (await client.get(f"{project}/plan")).json()
        assert plan["can_approve"], plan
        assert len(plan["slides"]) == 2
        assert (await client.post(f"{project}/plan/approve")).status_code == 200

        await chat(client, project, "Build the deck.")
        await writers_done(client, project, timeout=600)
        deck = (await client.get(f"{project}/deck")).json()
        assert len(deck["slides"]) == 2
        run = (await client.get(f"{project}/run")).json()
        slides = [SlideHtml.parse(slide["html"]) for slide in run["slides"]]
        found = await app.state.container.checker.check_all(slides, "green")
        assert found == [[], []]

        edited = await client.post(
            f"{project}/deck/slides/0/ai-edit",
            json={
                "outer_html": '<div class="t">Old title</div>',
                "instruction": "Replace the text with exactly: New title",
            },
        )
        assert edited.status_code == 200, edited.text
        assert "New title" in edited.json()["outer_html"]
        assert 'class="t"' in edited.json()["outer_html"]
        assert (await client.get(f"{project}/deck")).json() == deck
