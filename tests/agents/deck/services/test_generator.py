import json

import pytest
from agents import RunConfig, Runner
from agents.testing import ScriptedModel, assistant_message, function_call
from agents.usage import Usage

from decks.agents.deck.factories import build_deck_agent
from decks.agents.deck.services.generator import DeckGenerator
from decks.agents.exceptions import (
    PlanNotApprovedError,
)
from decks.models.plan import Plan
from decks.repos import Repos
from decks.repos.exceptions import TokenBudgetExceededError
from tests.agents.conftest import make_context


def _content(title: str, body: str = "Revenue grew 42%") -> list:
    spec = {
        "type": "cards",
        "title": title,
        "takeaway": "k",
        "cards": [{"heading": "A", "text": body}, {"heading": "B", "text": body}],
    }
    return [assistant_message(json.dumps(spec))]


async def test_generate_builds_all_slides(repos: Repos, approved_plan: Plan) -> None:
    await repos.plan.save(approved_plan)
    model = ScriptedModel([_content("One"), _content("Two")])
    report = await DeckGenerator.from_context(make_context(repos, model)).generate(
        await repos.plan.get()
    )
    deck = await repos.deck.get()
    assert deck is not None
    assert (report.built, report.failed, report.revision) == (2, [], 1)
    assert [s.id for s in deck.slides] == ["p1", "p2"]
    assert deck.slides[0].elements[0].id == "s1e1"
    assert deck.slides[1].elements[0].id == "s2e1"
    assert await repos.project.phase() == "generated"
    model.assert_complete()


async def test_second_run_rebuilds_every_slide(repos: Repos, approved_plan: Plan) -> None:
    await repos.plan.save(approved_plan)
    await DeckGenerator.from_context(
        make_context(repos, ScriptedModel([_content("One"), _content("Two")]))
    ).generate(await repos.plan.get())
    model = ScriptedModel([_content("One v2"), _content("Two v2")])
    report = await DeckGenerator.from_context(make_context(repos, model)).generate(
        await repos.plan.get()
    )
    assert (report.built, report.revision) == (2, 2)
    model.assert_complete()


async def test_bad_fill_falls_back_to_content(repos: Repos, approved_plan: Plan) -> None:
    await repos.plan.save(approved_plan.model_copy(update={"slides": approved_plan.slides[:1]}))
    bad = [assistant_message('{"type": "cards"}')]
    report = await DeckGenerator.from_context(
        make_context(repos, ScriptedModel([bad, bad]))
    ).generate(await repos.plan.get())
    assert report.built == 1
    assert any("fell back" in w for w in report.warnings)


@pytest.mark.parametrize("approved", [False])
async def test_precondition_not_approved(
    repos: Repos, approved_plan: Plan, *, approved: bool
) -> None:
    await repos.plan.save(approved_plan.model_copy(update={"approved": approved}))
    model = ScriptedModel([])
    with pytest.raises(PlanNotApprovedError):
        await DeckGenerator.from_context(make_context(repos, model)).generate(
            await repos.plan.get()
        )
    assert model.calls == ()


async def test_fix_slide_rebuilds_one_slide(repos: Repos, approved_plan: Plan) -> None:
    await repos.plan.save(approved_plan.model_copy(update={"slides": approved_plan.slides[:1]}))
    model = ScriptedModel([_content("One"), _content("Fixed")])
    generator = DeckGenerator.from_context(make_context(repos, model))
    plan = await repos.plan.get()
    await generator.generate(plan)
    issues = await generator.fix_slide(plan, "p1", "shorter")
    deck = await repos.deck.get()
    assert (issues, deck.revision) == ([], 2)
    model.assert_complete()


async def test_fix_slide_tool_uses_the_repair_budget(repos: Repos, approved_plan: Plan) -> None:
    await repos.plan.save(approved_plan.model_copy(update={"slides": approved_plan.slides[:1]}))
    filler = ScriptedModel([_content("One")] + [_content("Fixed")] * 3)
    ctx = make_context(repos, filler)
    await DeckGenerator.from_context(ctx).generate(await repos.plan.get())
    fix = {"slide_id": "p1", "instructions": "shorter"}
    agent_model = ScriptedModel(
        [
            *([function_call("fix_slide", fix, call_id=f"c{i}")] for i in range(4)),
            [assistant_message("Done.")],
        ]
    )

    await Runner.run(
        build_deck_agent(),
        "fix the slide",
        context=ctx,
        run_config=RunConfig(model=agent_model, tracing_disabled=True),
    )

    outputs = [
        item["output"]
        for item in agent_model.calls[-1].input
        if item.get("type") == "function_call_output"
    ]
    assert ctx.repairs_remaining == 0
    assert "no repair attempts remain" in outputs[-1]


async def test_missing_asset_falls_back_to_text_slide(repos: Repos, approved_plan: Plan) -> None:
    slide = approved_plan.slides[0].model_copy(
        update={
            "kind": "figure",
            "content": approved_plan.slides[0].content.model_copy(
                update={"image": "assets/v1.png"}
            ),
        }
    )
    await repos.plan.save(approved_plan.model_copy(update={"slides": [slide]}))
    model = ScriptedModel([])
    report = await DeckGenerator.from_context(make_context(repos, model)).generate(
        await repos.plan.get()
    )
    assert report.built == 1
    assert any("assets/v1.png is missing" in w for w in report.warnings)
    deck = await repos.deck.get()
    assert deck is not None
    assert deck.slides[0].kind == "cards"
    assert model.calls == ()


async def test_asset_path_is_resolved_before_fill(repos: Repos, approved_plan: Plan) -> None:
    from decks.visuals.models import VisualManifest

    await repos.assets.save(
        VisualManifest(id="v1", kind="diagram", alt="a", theme="green"), "<svg/>", b"png"
    )
    slide = approved_plan.slides[0].model_copy(
        update={
            "kind": "figure",
            "content": approved_plan.slides[0].content.model_copy(
                update={"image": "assets/v1.png"}
            ),
        }
    )
    await repos.plan.save(approved_plan.model_copy(update={"slides": [slide], "theme": "green"}))
    spec = {
        "type": "figure",
        "title": "T",
        "takeaway": "k",
        "image": "assets/v1.png",
        "caption": "c",
    }
    model = ScriptedModel([[assistant_message(json.dumps(spec))]])
    await DeckGenerator.from_context(make_context(repos, model)).generate(await repos.plan.get())
    prompt = json.dumps([str(call) for call in model.calls])
    assert "assets/v1.png" in prompt
    model.assert_complete()


async def test_image_kind_without_image_falls_back(repos: Repos, approved_plan: Plan) -> None:
    slide = approved_plan.slides[0].model_copy(update={"kind": "figure"})
    await repos.plan.save(approved_plan.model_copy(update={"slides": [slide]}))
    model = ScriptedModel([])
    report = await DeckGenerator.from_context(make_context(repos, model)).generate(
        await repos.plan.get()
    )
    deck = await repos.deck.get()
    assert deck is not None
    assert deck.slides[0].kind == "cards"
    assert any("needs an image" in w for w in report.warnings)
    assert model.calls == ()


async def test_fallback_keeps_the_picture_and_says_what_it_dropped(
    repos: Repos, approved_plan: Plan
) -> None:
    from decks.models.elements import Image, Text
    from decks.visuals.models import VisualManifest

    await repos.assets.save(
        VisualManifest(id="v1", kind="diagram", alt="a", theme="green"), "<svg/>", b"png"
    )
    content = approved_plan.slides[0].content.model_copy(
        update={
            "summary": "Attention(Q, K, V)",
            "points": ["first point"],
            "rows": [["Queries", "from the decoder"]],
            "image": "assets/v1.png",
        }
    )
    slide = approved_plan.slides[0].model_copy(update={"kind": "figure", "content": content})
    await repos.plan.save(approved_plan.model_copy(update={"slides": [slide], "theme": "green"}))
    bad = [assistant_message('{"type": "figure"}')]
    report = await DeckGenerator.from_context(
        make_context(repos, ScriptedModel([bad, bad]))
    ).generate(await repos.plan.get())
    deck = await repos.deck.get()
    assert deck is not None
    built = deck.slides[0]
    assert built.kind == "figure"
    assert any(isinstance(e, Image) for e in built.elements)
    texts = " ".join(e.text for e in built.elements if isinstance(e, Text))
    assert "Attention(Q, K, V)" in texts
    expected = "fell back to a plain figure slide (figure: ModelBehaviorError"
    assert any(expected in w for w in report.warnings)
    assert any("2 text lines are not on the slide" in w for w in report.warnings)


async def test_overflow_is_shrunk_instead_of_retried(repos: Repos, approved_plan: Plan) -> None:
    title = "A very long headline that goes on and on and on and on and on and on and on and on"
    await repos.plan.save(approved_plan.model_copy(update={"slides": approved_plan.slides[:1]}))
    model = ScriptedModel([_content(title)])
    report = await DeckGenerator.from_context(make_context(repos, model)).generate(
        await repos.plan.get()
    )
    assert report.warnings == []
    assert len(model.calls) == 1


async def test_generate_adds_the_tokens_of_each_slide_to_the_meter(
    repos: Repos, approved_plan: Plan
) -> None:
    await repos.plan.save(approved_plan)
    model = ScriptedModel(
        [_content("One"), _content("Two")],
        default_usage=Usage(requests=1, input_tokens=100, output_tokens=20, total_tokens=120),
    )
    context = make_context(repos, model)
    await DeckGenerator.from_context(context).generate(await repos.plan.get())
    assert context.meter.total.requests == 2
    assert context.meter.total.total == 240


async def test_the_context_stops_work_when_pending_tokens_use_the_budget(repos: Repos) -> None:
    await repos.usage.set_budget(100)
    context = make_context(repos)
    await context.ensure_budget()
    context.meter.add(Usage(requests=1, input_tokens=100))
    with pytest.raises(TokenBudgetExceededError):
        await context.ensure_budget()


async def test_a_build_stops_before_a_slide_when_the_budget_is_used_up(
    repos: Repos, approved_plan: Plan
) -> None:
    await repos.plan.save(approved_plan)
    await repos.usage.set_budget(100)
    model = ScriptedModel([_content("One"), _content("Two")])
    context = make_context(repos, model)
    context.meter.add(Usage(requests=1, input_tokens=100))
    with pytest.raises(TokenBudgetExceededError):
        await DeckGenerator.from_context(context).generate(await repos.plan.get())
    assert await repos.deck.find() is None
    assert await repos.project.phase() == "draft"
