import pytest

from decks.models.build import Phase
from decks.models.plan import ContentBlock, Plan, PlannedSlide, PlannedSlideInput, PlannedSlidePatch


def _draft(slide_id: str, title: str = "T") -> PlannedSlide:
    return PlannedSlide(id=slide_id, kind="cards", purpose="why", title=title)


def _plan(*ids: str) -> Plan:
    return Plan(slides=[_draft(i) for i in ids])


def _ids(plan: Plan) -> list[str]:
    return [s.id for s in plan.slides]


@pytest.mark.parametrize(
    ("after_id", "expected"),
    [
        (None, ["p1", "p2", "p3", "p4"]),
        ("p1", ["p1", "p4", "p2", "p3"]),
        ("p3", ["p1", "p2", "p3", "p4"]),
    ],
)
def test_inserted_goes_after_the_slide_or_to_the_end(
    after_id: str | None, expected: list[str]
) -> None:
    updated = _plan("p1", "p2", "p3").with_slides_inserted([_draft("p4")], after_id)
    assert _ids(updated) == expected


def test_inserted_keeps_the_original_plan() -> None:
    plan = _plan("p1")
    plan.with_slides_inserted([_draft("p2")], None)
    assert _ids(plan) == ["p1"]


def test_inserted_after_an_unknown_id_raises() -> None:
    with pytest.raises(ValueError):
        _plan("p1").with_slides_inserted([_draft("p2")], "p9")


def test_drafts_continue_the_numbering() -> None:
    item = PlannedSlideInput(purpose="why", title="A", kind="cards", content=ContentBlock())
    drafts = _plan("p1", "p4").drafts_from([item, item])
    assert [d.id for d in drafts] == ["p5", "p6"]
    assert drafts[0].title == "A"


def test_replaced_swaps_the_slide_with_the_same_id() -> None:
    updated = _plan("p1", "p2").with_slide_replaced(_draft("p2", "New"))
    assert [s.title for s in updated.slides] == ["T", "New"]


def test_without_slide_drops_it() -> None:
    assert _ids(_plan("p1", "p2", "p3").without_slide("p2")) == ["p1", "p3"]


@pytest.mark.parametrize(
    ("slide_id", "after_id", "expected"),
    [
        ("p3", None, ["p3", "p1", "p2"]),
        ("p1", "p2", ["p2", "p1", "p3"]),
        ("p1", "p3", ["p2", "p3", "p1"]),
        ("p2", "p1", ["p1", "p2", "p3"]),
    ],
)
def test_moved_goes_after_the_slide_or_to_the_start(
    slide_id: str, after_id: str | None, expected: list[str]
) -> None:
    assert _ids(_plan("p1", "p2", "p3").with_slide_moved(slide_id, after_id)) == expected


def test_patched_changes_only_the_given_fields() -> None:
    draft = _draft("p1")
    content = ContentBlock(points=["x"])
    changed = draft.patched(PlannedSlidePatch(title="New", content=content))
    assert (changed.title, changed.purpose, changed.kind) == ("New", "why", "cards")
    assert changed.content == content
    assert draft.title == "T"


@pytest.mark.parametrize("stored", ["generating", "generated"])
@pytest.mark.parametrize("plan", [Plan(), Plan(revision=2, approved=True)])
def test_phase_of_a_build_is_the_stored_one(plan: Plan, stored: Phase) -> None:
    assert plan.phase(stored) == stored


@pytest.mark.parametrize(
    ("plan", "expected"),
    [
        (Plan(), "draft"),
        (Plan(revision=1, meta={"audience": "board"}), "interviewing"),
        (
            Plan(
                revision=3,
                meta={"audience": "board", "slide_count": "1"},
                theme="green",
                slides=[_draft("p1")],
            ),
            "review",
        ),
        (Plan(revision=3, approved=True), "approved"),
    ],
)
def test_phase_before_the_build_comes_from_the_plan(plan: Plan, expected: Phase) -> None:
    assert plan.phase("draft") == expected


def test_first_title_is_trimmed_and_empty_without_slides() -> None:
    assert Plan().first_title == ""
    assert Plan(slides=[_draft("p1", "  Intro "), _draft("p2", "Next")]).first_title == "Intro"


def test_image_ids_list_the_uploaded_pictures_of_the_slides() -> None:
    def with_image(slide_id: str, image: str | None) -> PlannedSlide:
        return _draft(slide_id).model_copy(update={"content": ContentBlock(image=image)})

    plan = Plan(
        slides=[
            with_image("p1", "assets/v1.png"),
            with_image("p2", "assets/u2.jpg"),
            with_image("p5", "assets/u3.png"),
            with_image("p3", "https://example.com/a.png"),
            with_image("p4", None),
        ]
    )

    assert plan.image_ids == {"u2", "u3"}


def test_picture_of_a_slide_names_the_file_of_an_upload() -> None:
    slide = _draft("p1").model_copy(update={"content": ContentBlock(image="assets/u2.jpg")})
    picture = slide.picture

    assert picture is not None
    assert (picture.id, picture.name) == ("u2", "u2.jpg")
    assert _draft("p2").picture is None
