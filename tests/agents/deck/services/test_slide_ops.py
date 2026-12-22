import pytest

from decks.agents.deck.services.slide_ops import SlideOps
from decks.agents.exceptions import LastSlideError
from decks.models.plan import Plan
from decks.models.slides import Deck, Slide
from decks.repos import Repos
from decks.repos.exceptions import SlideNotFoundError
from decks.slides.models import SlideHtml
from tests.agents.deck.conftest import SECTION


@pytest.fixture
async def ops(repos: Repos, plan: Plan) -> SlideOps:
    await repos.plan.save(plan)
    slides = [Slide(id=s.id, html=f"{SECTION}{s.id}") for s in plan.slides]
    await repos.deck.save(Deck(revision=1, theme="green", slides=slides))
    return SlideOps(repos.plan, repos.deck)


async def ids(repos: Repos) -> tuple[list[str], list[str]]:
    return (
        [s.id for s in (await repos.deck.get()).slides],
        [s.id for s in (await repos.plan.get()).slides],
    )


async def test_add_blank_adds_a_section_to_the_deck_and_the_plan(
    ops: SlideOps, repos: Repos
) -> None:
    result = await ops.add_blank("p1")

    assert (result.slide_id, result.slide_ids, result.revision) == ("p3", ["p1", "p3", "p2"], 2)
    assert await ids(repos) == (["p1", "p3", "p2"], ["p1", "p3", "p2"])
    blank = (await repos.deck.get()).slides[1]
    assert SlideHtml.parse(blank.html).text.startswith("<section")


async def test_add_blank_at_the_end(ops: SlideOps, repos: Repos) -> None:
    await ops.add_blank(None)

    assert (await ids(repos))[0] == ["p1", "p2", "p3"]


async def test_add_after_an_unknown_slide(ops: SlideOps, repos: Repos) -> None:
    with pytest.raises(SlideNotFoundError):
        await ops.add_blank("p9")

    assert (await repos.deck.get()).revision == 1


async def test_duplicate_copies_the_html_with_a_new_id(ops: SlideOps, repos: Repos) -> None:
    result = await ops.duplicate("p2")

    deck = await repos.deck.get()
    assert result.slide_id == "p3"
    assert [s.id for s in deck.slides] == ["p1", "p2", "p3"]
    assert deck.slides[2].html == deck.slides[1].html
    copy = (await repos.plan.get()).slide("p3")
    assert copy is not None
    assert copy.title == "Slide 2"


async def test_remove_drops_the_slide_from_both(ops: SlideOps, repos: Repos) -> None:
    await ops.remove("p1")

    assert await ids(repos) == (["p2"], ["p2"])


async def test_the_last_slide_stays(ops: SlideOps, repos: Repos) -> None:
    await ops.remove("p1")

    with pytest.raises(LastSlideError):
        await ops.remove("p2")


async def test_remove_of_an_unknown_slide(ops: SlideOps) -> None:
    with pytest.raises(SlideNotFoundError):
        await ops.remove("p9")


async def test_move_puts_the_slide_after_another(ops: SlideOps, repos: Repos) -> None:
    await ops.add_blank(None)

    result = await ops.move("p1", "p2")

    assert result.slide_ids == ["p2", "p1", "p3"]
    assert await ids(repos) == (["p2", "p1", "p3"], ["p2", "p1", "p3"])


async def test_move_to_the_start(ops: SlideOps, repos: Repos) -> None:
    await ops.move("p2", None)

    assert (await ids(repos))[0] == ["p2", "p1"]


async def test_move_after_itself_or_an_unknown_slide_fails(ops: SlideOps) -> None:
    with pytest.raises(SlideNotFoundError):
        await ops.move("p1", "p1")
    with pytest.raises(SlideNotFoundError):
        await ops.move("p9", None)


async def test_a_copy_of_an_edited_slide_is_edited_too(ops: SlideOps, repos: Repos) -> None:
    deck = await repos.deck.get()
    mine = deck.slides[1].model_copy(update={"edited": True})
    await repos.deck.save(deck.with_slide(1, mine))

    await ops.duplicate("p2")

    assert (await repos.deck.get()).edited_ids == ["p2", "p3"]
