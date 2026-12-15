from unittest.mock import AsyncMock, create_autospec

import pytest
from agents.testing import ScriptedModel, assistant_message

from decks.agents.deck.models import BLANK_KIND, SlideBrief
from decks.agents.deck.services.critic import SlideCritic
from decks.agents.exceptions import SlideNotWrittenError
from decks.agents.usage import UsageMeter
from decks.models.plan import ContentBlock, Plan
from decks.models.upload import UploadManifest
from decks.slides.models import Issue
from tests.agents.deck.conftest import BAD, SECTION, autospec_checker, make_writer

ERROR = Issue(code="no-takeaway", message="add a takeaway")


async def test_a_clean_slide_is_kept_after_one_try(brief: SlideBrief) -> None:
    model = ScriptedModel([[assistant_message(f"```html\n{SECTION}\n```")]])
    checker = autospec_checker()
    checker.check.return_value = []

    written = await make_writer(model, checker).write(brief, meter=UsageMeter())

    assert written.html.text == SECTION
    assert (written.attempts, written.ok) == (1, True)
    model.assert_complete()


async def test_the_issues_go_back_to_the_model(brief: SlideBrief) -> None:
    model = ScriptedModel([[assistant_message(BAD)], [assistant_message(SECTION)]])
    checker = autospec_checker()
    checker.check.side_effect = [[ERROR], []]

    written = await make_writer(model, checker).write(brief, meter=UsageMeter())

    assert (written.html.text, written.attempts) == (SECTION, 2)
    retry = str(model.calls[1].input[-1])
    assert "[no-takeaway] add a takeaway" in retry
    assert BAD in str(model.calls[1].input)


async def test_the_try_with_the_fewest_errors_is_kept(brief: SlideBrief) -> None:
    worse = '<section class="slide"><div class="t">worse</div></section>'
    model = ScriptedModel([[assistant_message(worse)], [assistant_message(BAD)]])
    checker = autospec_checker()
    checker.check.side_effect = [[ERROR, ERROR], [ERROR]]

    written = await make_writer(model, checker, max_attempts=2).write(brief, meter=UsageMeter())

    assert written.html.text == BAD
    assert len(written.errors) == 1
    assert written.attempts == 2


async def test_a_reply_without_section_is_asked_again(brief: SlideBrief) -> None:
    model = ScriptedModel([[assistant_message("sorry")], [assistant_message(SECTION)]])
    checker = autospec_checker()
    checker.check.return_value = []

    written = await make_writer(model, checker).write(brief, meter=UsageMeter())

    assert written.attempts == 2
    assert "<section>" in str(model.calls[1].input[-1])


async def test_no_section_in_any_try_raises(brief: SlideBrief) -> None:
    model = ScriptedModel([[assistant_message("no")], [assistant_message("no")]])

    with pytest.raises(SlideNotWrittenError) as info:
        await make_writer(model, autospec_checker(), max_attempts=2).write(
            brief, meter=UsageMeter()
        )

    assert info.value.slide_id == "p1"


async def test_the_critic_runs_only_after_the_checks_pass(brief: SlideBrief) -> None:
    model = ScriptedModel([[assistant_message(BAD)], [assistant_message(SECTION)]])
    checker = autospec_checker()
    checker.check.side_effect = [[ERROR, ERROR], []]
    critic = create_autospec(SlideCritic, instance=True)
    critic.review = AsyncMock(return_value=[Issue(code="visual", message="arrow missing")])

    written = await make_writer(model, checker, critic, max_attempts=2).write(
        brief, meter=UsageMeter()
    )

    critic.review.assert_awaited_once()
    assert [i.code for i in written.errors] == ["visual"]


async def test_the_budget_is_checked_before_each_call(brief: SlideBrief) -> None:
    model = ScriptedModel([[assistant_message(SECTION)]])
    checker = autospec_checker()
    checker.check.return_value = []
    budget = AsyncMock()

    await make_writer(model, checker).write(brief, meter=UsageMeter(), budget_check=budget)

    budget.assert_awaited_once()


async def test_the_tokens_of_each_try_reach_the_meter(brief: SlideBrief) -> None:
    model = ScriptedModel([[assistant_message(SECTION)]])
    checker = autospec_checker()
    checker.check.return_value = []
    meter = UsageMeter()

    await make_writer(model, checker).write(brief, meter=meter)

    assert meter.total.requests == 1


async def test_a_picture_that_the_brief_does_not_list_is_an_error(plan: Plan) -> None:
    upload = UploadManifest(
        id="u1", path="assets/u1.png", alt="a", name="a.png", mime="image/png", width=1, height=1
    )
    brief = SlideBrief.of(plan, plan.slides[0], [upload])
    shown = '<section class="slide"><img src="assets/u9.png"></section>'
    model = ScriptedModel([[assistant_message(shown)]])
    checker = autospec_checker()
    checker.check.return_value = []

    written = await make_writer(model, checker, max_attempts=1).write(brief, meter=UsageMeter())

    assert [i.code for i in written.errors] == ["unknown-picture"]


async def test_the_picture_of_the_plan_must_be_shown(plan: Plan) -> None:
    upload = UploadManifest(
        id="u1", path="assets/u1.png", alt="a", name="a.png", mime="image/png", width=1, height=1
    )
    slide = plan.slides[0].model_copy(update={"content": ContentBlock(image="assets/u1.png")})
    brief = SlideBrief.of(plan.model_copy(update={"slides": [slide]}), slide, [upload])
    model = ScriptedModel([[assistant_message(SECTION)]])
    checker = autospec_checker()
    checker.check.return_value = []

    written = await make_writer(model, checker, max_attempts=1).write(brief, meter=UsageMeter())

    assert [i.code for i in written.errors] == ["missing-picture"]


def test_an_added_slide_is_never_the_cover_or_the_end(plan: Plan) -> None:
    added = plan.slides[-1].model_copy(update={"kind": BLANK_KIND})
    shown = plan.model_copy(update={"slides": [*plan.slides[:-1], added]})

    brief = SlideBrief.of(shown, added, [])

    assert (brief.number, brief.is_first, brief.is_last) == (len(shown.slides), False, False)
