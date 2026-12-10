from collections.abc import Awaitable, Callable

import pytest

from decks.models.plan import ContentBlock, Plan, PlannedSlide, PlannedSlideInput, PlannedSlidePatch
from decks.repos import Repos
from decks.repos.exceptions import SlideNotFoundError


async def _add(repos: Repos, title: str, *, after_id: str | None = None) -> PlannedSlide:
    draft, _ = await repos.plan.add_slide(
        after_id=after_id, purpose="why", title=title, kind="content", content=ContentBlock()
    )
    return draft


def _ids(plan: Plan) -> list[str]:
    return [s.id for s in plan.slides]


async def test_get_is_empty_without_a_file(repos: Repos) -> None:
    assert await repos.plan.get() == Plan()


async def test_commit_counts_the_revision_and_saves(repos: Repos) -> None:
    saved = await repos.plan.commit(Plan(meta={"audience": "board"}))
    assert saved.revision == 1
    assert await repos.plan.get() == saved


async def test_commit_leaves_the_approval_as_it_is(repos: Repos) -> None:
    assert (await repos.plan.commit(Plan(approved=True))).approved


async def test_add_slide_returns_the_draft_and_the_saved_plan(repos: Repos) -> None:
    draft, plan = await repos.plan.add_slide(
        after_id=None, purpose="why", title="A", kind="content", content=ContentBlock()
    )
    assert (draft.id, plan.revision, _ids(plan)) == ("p1", 1, ["p1"])


async def test_add_slide_goes_after_the_given_slide(repos: Repos) -> None:
    await _add(repos, "A")
    await _add(repos, "B")
    await _add(repos, "C", after_id="p1")
    assert _ids(await repos.plan.get()) == ["p1", "p3", "p2"]


async def test_add_slides_adds_many_in_order_with_one_revision(repos: Repos) -> None:
    await _add(repos, "A")
    items = [
        PlannedSlideInput(purpose="why", title=t, kind="content", content=ContentBlock())
        for t in "BC"
    ]
    plan = await repos.plan.add_slides(items, after_id="p1")
    assert (_ids(plan), plan.revision) == (["p1", "p2", "p3"], 2)


async def test_update_slide_changes_only_the_patch(repos: Repos) -> None:
    await _add(repos, "A")
    draft, plan = await repos.plan.update_slide("p1", PlannedSlidePatch(title="New"))
    assert (draft.title, draft.purpose) == ("New", "why")
    assert plan.slides[0] == draft


async def test_remove_slide(repos: Repos) -> None:
    await _add(repos, "A")
    await _add(repos, "B")
    assert _ids(await repos.plan.remove_slide("p1")) == ["p2"]


async def test_move_slide(repos: Repos) -> None:
    for title in "ABC":
        await _add(repos, title)
    assert _ids(await repos.plan.move_slide("p3", None)) == ["p3", "p1", "p2"]
    assert _ids(await repos.plan.move_slide("p3", "p1")) == ["p1", "p3", "p2"]


@pytest.mark.parametrize(
    ("operation", "missing_id"),
    [
        (lambda r: r.plan.update_slide("p9", PlannedSlidePatch(title="x")), "p9"),
        (lambda r: r.plan.remove_slide("p9"), "p9"),
        (lambda r: r.plan.move_slide("p9", None), "p9"),
        (lambda r: r.plan.move_slide("p1", "p9"), "p9"),
        (lambda r: r.plan.move_slide("p1", "p1"), "p1"),
        (lambda r: r.plan.add_slides([], after_id="p9"), "p9"),
    ],
)
async def test_unknown_slide_raises_and_saves_nothing(
    repos: Repos, operation: Callable[[Repos], Awaitable[object]], missing_id: str
) -> None:
    await _add(repos, "A")
    with pytest.raises(SlideNotFoundError) as error:
        await operation(repos)
    assert error.value.slide_id == missing_id
    assert (await repos.plan.get()).revision == 1
