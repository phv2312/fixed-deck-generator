import json

from agents.testing import ScriptedModel, assistant_message

from decks.agents.deck.services.generator import DeckGenerator
from decks.models.plan import Plan
from decks.models.theme import THEMES
from decks.repos import Repos
from tests.agents.conftest import make_context


def _content(title: str) -> list:
    spec = {
        "type": "cards",
        "title": title,
        "takeaway": "k",
        "cards": [
            {"heading": "A", "text": "Revenue grew 42%"},
            {"heading": "B", "text": "Revenue grew 42%"},
        ],
    }
    return [assistant_message(json.dumps(spec))]


async def _generate(repos: Repos, plan: Plan) -> int:
    await repos.plan.save(plan)
    model = ScriptedModel([_content(s.title) for s in plan.slides])
    report = await DeckGenerator.from_context(make_context(repos, model)).generate(
        await repos.plan.get()
    )
    model.assert_complete()
    return report.revision


async def test_removed_slide_is_dropped(repos: Repos, approved_plan: Plan) -> None:
    revision = await _generate(repos, approved_plan)
    plan = approved_plan.model_copy(update={"slides": approved_plan.slides[1:]})
    assert await _generate(repos, plan) == revision + 1
    deck = await repos.deck.get()
    assert [s.id for s in deck.slides] == ["p2"]
    assert deck.slides[0].elements[0].id == "s1e1"


async def test_reordered_slides_follow_plan(repos: Repos, approved_plan: Plan) -> None:
    revision = await _generate(repos, approved_plan)
    plan = approved_plan.model_copy(update={"slides": approved_plan.slides[::-1]})
    assert await _generate(repos, plan) == revision + 1
    deck = await repos.deck.get()
    assert [s.id for s in deck.slides] == ["p2", "p1"]
    assert deck.slides[0].elements[0].id == "s1e1"
    assert deck.slides[1].elements[0].id == "s2e1"


async def test_theme_change_updates_palette(repos: Repos, approved_plan: Plan) -> None:
    revision = await _generate(repos, approved_plan)
    plan = approved_plan.model_copy(update={"theme": "orange"})
    assert await _generate(repos, plan) == revision + 1
    deck = await repos.deck.get()
    assert (deck.theme, deck.palette) == ("orange", THEMES["orange"])
