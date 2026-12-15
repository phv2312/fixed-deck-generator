import pytest

from decks.agents.catalog import SlideCatalog
from decks.agents.interview.services.variety import VarietyPolicy
from decks.models.plan import Plan, PlannedSlide


def _plan(*kinds: str | None) -> Plan:
    slides = [
        PlannedSlide(id=f"p{i}", kind=k, purpose="x", title=f"T{i}") for i, k in enumerate(kinds, 1)
    ]
    return Plan(slides=slides)


@pytest.fixture
def policy() -> VarietyPolicy:
    return VarietyPolicy(SlideCatalog())


@pytest.mark.parametrize(
    "kinds",
    [
        ("cover", "funnel", "flow", "matrix", "closing"),
        ("cover", "compare", "decision", "code", "closing"),
    ],
)
def test_three_in_a_row_from_one_family(policy: VarietyPolicy, kinds: tuple[str, ...]) -> None:
    found = policy.violations(_plan(*kinds), complete=False)
    assert [v.slide_id for v in found] == ["p4"]


@pytest.mark.parametrize(
    "kinds",
    [
        ("cover", "funnel", "flow", "cards", "closing"),
        ("cover", "funnel", None, "flow", "closing"),
    ],
)
def test_no_violation(policy: VarietyPolicy, kinds: tuple[str | None, ...]) -> None:
    assert policy.violations(_plan(*kinds), complete=True) == []


@pytest.mark.parametrize(
    ("kinds", "slide_ids"),
    [
        (("cards", "table", "closing"), ["p1"]),
        (("cover", "table", "cards"), ["p3"]),
        (("cards", "table", "cards"), ["p1", "p3"]),
        (("cover",), []),
    ],
)
def test_first_and_last_slide(
    policy: VarietyPolicy, kinds: tuple[str, ...], slide_ids: list[str]
) -> None:
    found = policy.violations(_plan(*kinds), complete=True)
    assert [v.slide_id for v in found] == slide_ids


def test_ends_are_not_checked_while_the_plan_grows(policy: VarietyPolicy) -> None:
    assert policy.violations(_plan("cards", "table"), complete=False) == []


def _visual_ids(found: list) -> list[str]:
    return [v.slide_id for v in found if "visual slide" in v.message]


def test_long_deck_without_visual_gets_advice(policy: VarietyPolicy) -> None:
    kinds = ("cover", "cards", "compare", "decision", "cards", "closing")
    assert _visual_ids(policy.violations(_plan(*kinds), complete=True)) == ["p6"]


def _with_images(plan: Plan, *indexes: int) -> Plan:
    for index in indexes:
        plan = _with_image(plan, index, "assets/v1.png")
    return plan


SIX = ("cover", "cards", "compare", "decision", "cards", "closing")


def test_a_deck_needs_one_picture_slide_in_three(policy: VarietyPolicy) -> None:
    one = _with_images(_plan(*SIX), 1)
    assert _visual_ids(policy.violations(one, complete=True)) == ["p6"]
    two = _with_images(_plan(*SIX), 1, 4)
    assert _visual_ids(policy.violations(two, complete=True)) == []


def test_a_short_deck_needs_no_picture(policy: VarietyPolicy) -> None:
    plan = _plan("cover", "cards", "compare", "decision", "closing")
    assert _visual_ids(policy.violations(plan, complete=True)) == []


def test_a_chart_or_a_diagram_kind_is_not_a_picture(policy: VarietyPolicy) -> None:
    plan = _plan("cover", "chart", "flow", "funnel", "matrix", "closing")
    assert _visual_ids(policy.violations(plan, complete=True)) == ["p6"]


def test_visual_rule_off_without_chrome() -> None:
    policy = VarietyPolicy(SlideCatalog(), visuals_available=False)
    kinds = ("cover", "cards", "compare", "decision", "cards", "closing")
    assert _visual_ids(policy.violations(_plan(*kinds), complete=True)) == []


def test_visual_rule_waits_for_complete_plan(policy: VarietyPolicy) -> None:
    kinds = ("cover", "cards", "compare", "decision", "cards", "closing")
    assert _visual_ids(policy.violations(_plan(*kinds), complete=False)) == []
    unset = ("cover", "cards", "compare", None, "cards", "closing")
    assert _visual_ids(policy.violations(_plan(*unset), complete=True)) == []


def _with_image(plan: Plan, index: int, image: str | None) -> Plan:
    slide = plan.slides[index]
    changed = slide.model_copy(
        update={"content": slide.content.model_copy(update={"image": image})}
    )
    slides = [*plan.slides[:index], changed, *plan.slides[index + 1 :]]
    return plan.model_copy(update={"slides": slides})


def test_kind_that_needs_an_image_without_one(policy: VarietyPolicy) -> None:
    plan = _plan("cover", "figure", "cards")
    found = policy.violations(plan, complete=False)
    assert [v.slide_id for v in found] == ["p2"]
    assert "create_diagram" in found[0].message


def test_image_present_or_text_kind_is_fine(policy: VarietyPolicy) -> None:
    plan = _with_image(_plan("cover", "figure", "cards"), 1, "assets/v1.png")
    assert policy.violations(plan, complete=False) == []


def test_missing_image_advice_without_chrome() -> None:
    policy = VarietyPolicy(SlideCatalog(), visuals_available=False)
    found = policy.violations(_plan("cover", "figure"), complete=False)
    assert "create_" not in found[0].message
    assert "without a picture" in found[0].message
