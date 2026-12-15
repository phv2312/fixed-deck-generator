from unittest.mock import AsyncMock, create_autospec

from agents import Agent
from agents.testing import ScriptedModel, assistant_message

from decks.agents.deck.models import Critique
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.critic import SlideCritic
from decks.agents.usage import UsageMeter
from decks.slides.models import SlideHtml
from decks.slides.render import SlideRenderer
from tests.agents.deck.conftest import SECTION, run_config

PNG = b"\x89PNG-fake"


def make_critic(model: ScriptedModel, renderer: SlideRenderer) -> SlideCritic:
    agent = Agent[None](name="slide-critic", instructions="review", output_type=Critique)
    return SlideCritic(agent, renderer, DeckPrompts(), run_config(model))


def make_renderer() -> SlideRenderer:
    renderer = create_autospec(SlideRenderer, instance=True)
    renderer.png = AsyncMock(return_value=PNG)
    return renderer


async def test_the_screenshot_goes_to_the_model_and_the_issues_come_back() -> None:
    reply = '{"issues": [{"where": "title", "problem": "tiny", "fix": "enlarge"}]}'
    model = ScriptedModel([[assistant_message(reply)]])
    renderer = make_renderer()
    meter = UsageMeter()

    issues = await make_critic(model, renderer).review(
        SlideHtml(text=SECTION), "green", "brief", meter=meter
    )

    assert [i.code for i in issues] == ["visual"]
    assert "Fix: enlarge" in issues[0].message
    content = model.calls[0].input[0]["content"]
    assert [part["type"] for part in content] == ["input_text", "input_image"]
    assert content[1]["image_url"].startswith("data:image/png;base64,")
    assert meter.total.requests == 1


async def test_a_good_slide_has_no_issue() -> None:
    model = ScriptedModel([[assistant_message('{"issues": []}')]])

    issues = await make_critic(model, make_renderer()).review(
        SlideHtml(text=SECTION), "green", "brief", meter=UsageMeter()
    )

    assert issues == []


async def test_an_unreadable_review_is_a_warning() -> None:
    model = ScriptedModel([[assistant_message("looks fine")]])

    [issue] = await make_critic(model, make_renderer()).review(
        SlideHtml(text=SECTION), "green", "brief", meter=UsageMeter()
    )

    assert (issue.code, issue.is_error) == ("critic-unreadable", False)


async def test_the_pictures_reach_the_renderer() -> None:
    model = ScriptedModel([[assistant_message('{"issues": []}')]])
    renderer = make_renderer()

    await make_critic(model, renderer).review(
        SlideHtml(text=SECTION), "green", "b", meter=UsageMeter(), images={"u1.png": "data:x"}
    )

    renderer.png.assert_awaited_once_with(
        SlideHtml(text=SECTION), "green", images={"u1.png": "data:x"}
    )
