import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from decks.models.plan import Plan, PlannedSlide
from decks.models.slides import Deck
from decks.repos import Repos


@pytest.fixture
async def repos(client: AsyncClient, app: FastAPI, deck: Deck) -> Repos:
    created = (await client.post("/api/v1/projects", json={"name": "Deck"})).json()
    repos = await app.state.container.repositories.for_project(created["id"])
    drafts = [PlannedSlide(id=s.id, kind="blank", purpose="p", title=s.id) for s in deck.slides]
    plan = Plan(
        approved=True,
        meta={"audience": "board", "slide_count": "2"},
        theme="green",
        slides=drafts,
    )
    await repos.plan.save(plan)
    await repos.deck.save(deck)
    await repos.project.set_phase("generated")
    return repos


@pytest.fixture
def base(repos: Repos) -> str:
    return f"/api/v1/projects/{repos.project_id}/deck"


def section(text: str) -> str:
    return (
        f'<section class="slide"><div class="t">{text}</div><div class="take">Why</div></section>'
    )
