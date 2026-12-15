import pytest

from decks.agents.context import ProjectContext
from decks.agents.exceptions import (
    MetaLengthMismatchError,
    PlanIncompleteError,
    PlanMetaMissingError,
)
from decks.agents.interview.services.interview import InterviewService
from decks.models.exceptions import InvalidSlideCountError, InvalidThemeError
from decks.models.plan import ContentBlock, PlannedSlideInput, PlannedSlidePatch
from decks.repos import Repos
from decks.repos.exceptions import SlideNotFoundError
from tests.agents.conftest import make_context
from tests.conftest import phase_of

REQUIRED = ["audience", "slide_count", "theme"]
VALUES = ["board", "2", "green"]


@pytest.fixture
def ctx(repos: Repos) -> ProjectContext:
    return make_context(repos)


async def test_phase_moves_from_draft_to_review(ctx: ProjectContext) -> None:
    assert await phase_of(ctx.repos) == "draft"
    await InterviewService.from_context(ctx).set_metas(REQUIRED, VALUES)
    assert await phase_of(ctx.repos) == "interviewing"
    await InterviewService.from_context(ctx).add_slide(
        after_id=None, purpose="open", title="Hi", kind="cover", content=ContentBlock()
    )
    assert await phase_of(ctx.repos) == "review"
    assert (await InterviewService.from_context(ctx).read()).revision == 2


async def test_edit_before_approval_keeps_the_plan_unapproved(ctx: ProjectContext) -> None:
    await InterviewService.from_context(ctx).set_metas(REQUIRED, VALUES)
    await InterviewService.from_context(ctx).add_slide(
        after_id=None, purpose="p", title="t", kind=None, content=ContentBlock()
    )
    plan = await InterviewService.from_context(ctx).set_metas(["tone"], ["formal"])
    assert not plan.approved
    assert await phase_of(ctx.repos) == "review"


async def test_approve_moves_the_phase_and_an_edit_keeps_it(ctx: ProjectContext) -> None:
    await InterviewService.from_context(ctx).set_metas(REQUIRED, VALUES)
    await InterviewService.from_context(ctx).add_slide(
        after_id=None, purpose="p", title="t", kind=None, content=ContentBlock()
    )
    await InterviewService.from_context(ctx).approve()
    assert await phase_of(ctx.repos) == "approved"

    plan = await InterviewService.from_context(ctx).set_metas(["tone"], ["formal"])

    assert plan.approved
    assert await phase_of(ctx.repos) == "approved"


async def test_approve_requires_complete_plan(ctx: ProjectContext) -> None:
    await InterviewService.from_context(ctx).set_metas(["tone"], ["formal"])
    with pytest.raises(PlanIncompleteError) as info:
        await InterviewService.from_context(ctx).approve()
    assert info.value.missing == ["audience", "slide_count", "theme", "slides"]


@pytest.mark.parametrize(
    ("key", "value", "error"),
    [
        ("theme", "purple", InvalidThemeError),
        ("slide_count", "many", InvalidSlideCountError),
        ("slide_count", "0", InvalidSlideCountError),
        ("slide_count", "-3", InvalidSlideCountError),
    ],
)
async def test_invalid_meta(
    ctx: ProjectContext, key: str, value: str, error: type[Exception]
) -> None:
    with pytest.raises(error):
        await InterviewService.from_context(ctx).set_metas([key], [value])


async def test_slide_crud(ctx: ProjectContext) -> None:
    svc = InterviewService.from_context(ctx)
    await svc.set_metas(REQUIRED, VALUES)
    first, _ = await svc.add_slide(
        after_id=None, purpose="a", title="A", kind=None, content=ContentBlock()
    )
    third, _ = await svc.add_slide(
        after_id=None, purpose="c", title="C", kind=None, content=ContentBlock()
    )
    second, _ = await svc.add_slide(
        after_id=first.id, purpose="b", title="B", kind=None, content=ContentBlock()
    )
    assert [s.id for s in (await svc.read()).slides] == [first.id, second.id, third.id]
    changed, _ = await svc.update_slide(second.id, PlannedSlidePatch(title="B2", kind="closing"))
    assert (changed.title, changed.kind) == ("B2", "closing")
    plan = await svc.remove_slide(first.id)
    assert [s.id for s in plan.slides] == [second.id, third.id]


async def test_unknown_slide(ctx: ProjectContext) -> None:
    with pytest.raises(SlideNotFoundError):
        await InterviewService.from_context(ctx).remove_slide("p9")


async def test_a_kind_is_a_free_hint(ctx: ProjectContext) -> None:
    svc = InterviewService.from_context(ctx)
    await svc.set_metas(REQUIRED, VALUES)
    draft, _ = await svc.add_slide(
        after_id=None, purpose="x", title="x", kind="a ring of nodes", content=ContentBlock()
    )
    assert draft.kind == "a ring of nodes"


def _slide(title: str, kind: str) -> PlannedSlideInput:
    return PlannedSlideInput(purpose="p", title=title, kind=kind, content=ContentBlock())


async def test_set_metas_sets_all_keys_in_one_commit(ctx: ProjectContext) -> None:
    plan = await InterviewService.from_context(ctx).set_metas(
        ["audience", "theme"], ["board", "orange"]
    )
    assert (plan.meta, plan.theme, plan.revision) == ({"audience": "board"}, "orange", 1)


async def test_set_metas_rejects_unequal_lists(ctx: ProjectContext) -> None:
    with pytest.raises(MetaLengthMismatchError):
        await InterviewService.from_context(ctx).set_metas(["audience", "theme"], ["board"])
    assert (await InterviewService.from_context(ctx).read()).revision == 0


async def test_slides_need_the_required_meta(ctx: ProjectContext) -> None:
    with pytest.raises(PlanMetaMissingError):
        await InterviewService.from_context(ctx).add_slides([_slide("A", "cover")], after_id=None)


async def test_add_slides_inserts_in_order_in_one_commit(ctx: ProjectContext) -> None:
    svc = InterviewService.from_context(ctx)
    await svc.set_metas(REQUIRED, VALUES)
    plan = await svc.add_slides([_slide("A", "cover"), _slide("C", "cards")], after_id=None)
    revision = plan.revision
    plan = await svc.add_slides([_slide("B", "cards")], after_id="p1")
    assert [s.title for s in plan.slides] == ["A", "B", "C"]
    assert [s.id for s in plan.slides] == ["p1", "p3", "p2"]
    assert plan.revision == revision + 1


async def test_move_slide(ctx: ProjectContext) -> None:
    svc = InterviewService.from_context(ctx)
    await svc.set_metas(REQUIRED, VALUES)
    await svc.add_slides([_slide(t, "cards") for t in "ABC"], after_id=None)
    plan = await svc.move_slide("p1", "p3")
    assert [s.title for s in plan.slides] == ["B", "C", "A"]
    plan = await svc.move_slide("p1", None)
    assert [s.title for s in plan.slides] == ["A", "B", "C"]


async def test_remove_meta_clears_the_theme(ctx: ProjectContext) -> None:
    await InterviewService.from_context(ctx).set_metas(REQUIRED, VALUES)
    plan = await InterviewService.from_context(ctx).remove_meta("theme")
    assert (plan.theme, plan.meta_gaps) == (None, ["theme"])
