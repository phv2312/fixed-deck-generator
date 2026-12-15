from typing import Self

from decks.agents.catalog import SlideCatalog
from decks.agents.context import ProjectContext
from decks.agents.models import VarietyViolation
from decks.models.plan import Plan

MAX_FAMILY_RUN = 2  # slides in a row from one family
OPENING_KIND = "cover"
CLOSING_KINDS = ("closing",)

MIN_SLIDES_FOR_VISUAL = 6  # a deck this long must carry pictures
SLIDES_PER_PICTURE = 3  # one picture for every 3 slides: the audience should see, not only read


class VarietyPolicy:
    def __init__(self, catalog: SlideCatalog, *, visuals_available: bool = True) -> None:
        self._catalog = catalog
        self._visuals_available = visuals_available

    @classmethod
    def from_context(cls, ctx: ProjectContext) -> Self:
        return cls(ctx.catalog, visuals_available=ctx.visuals.available)

    def violations(self, plan: Plan, *, complete: bool) -> list[VarietyViolation]:
        found = [
            *self._family_runs(plan),
            *self._missing_images(plan),
            *self._hidden_images(plan),
        ]
        if complete:
            found.extend(self._ends(plan))
            found.extend(self._visual(plan))
        return found

    def _missing_images(self, plan: Plan) -> list[VarietyViolation]:
        found: list[VarietyViolation] = []
        for slide in plan.slides:
            if slide.kind is None or slide.kind not in self._catalog:
                continue
            if "image" not in self._catalog.required_fields(slide.kind) or slide.content.image:
                continue
            fix = (
                "call create_diagram with real content and set content.image to the "
                "returned path, or choose a kind without a picture"
                if self._visuals_available
                else "choose a kind without a picture"
            )
            found.append(
                VarietyViolation(
                    slide_id=slide.id,
                    message=(
                        f"slide {slide.id} has kind {slide.kind}, which needs content.image; {fix}"
                    ),
                )
            )
        return found

    def _hidden_images(self, plan: Plan) -> list[VarietyViolation]:
        allowed = ", ".join(self._catalog.picture_kinds)
        return [
            VarietyViolation(
                slide_id=s.id,
                message=(
                    f"slide {s.id} has content.image, but kind {s.kind} cannot show a picture; "
                    f"choose one of: {allowed}"
                ),
            )
            for s in plan.slides
            if s.content.image
            and s.kind is not None
            and s.kind in self._catalog
            and not self._catalog.shows_picture(s.kind)
        ]

    def _visual(self, plan: Plan) -> list[VarietyViolation]:
        if not self._visuals_available or len(plan.slides) < MIN_SLIDES_FOR_VISUAL:
            return []
        if any(s.kind is None for s in plan.slides):
            return []
        wanted = len(plan.slides) // SLIDES_PER_PICTURE
        have = sum(1 for s in plan.slides if s.content.image)
        if have >= wanted:
            return []
        return [
            VarietyViolation(
                slide_id=plan.slides[-1].id,
                message=(
                    f"the deck has {len(plan.slides)} slides and {have} picture slides; it needs "
                    f"at least {wanted} visual slides. Call create_diagram for a topology, a "
                    "request path, a split of traffic, a failure or a layout with zones, "
                    "create_mockup for a screen, and put each on a figure slide. Do not draw a "
                    "picture without real content"
                ),
            )
        ]

    def _family_runs(self, plan: Plan) -> list[VarietyViolation]:
        found: list[VarietyViolation] = []
        size = MAX_FAMILY_RUN + 1
        for start in range(len(plan.slides) - size + 1):
            window = plan.slides[start : start + size]
            if any(s.kind is None for s in window):
                continue
            families = {self._catalog.family_of(s.kind) for s in window if s.kind}
            if len(families) == 1:
                found.append(
                    VarietyViolation(
                        slide_id=window[-1].id,
                        message=(
                            f"slides {', '.join(s.id for s in window)} all use the family "
                            f"{families.pop()}; at most {MAX_FAMILY_RUN} in a row are allowed"
                        ),
                    )
                )
        return found

    def _ends(self, plan: Plan) -> list[VarietyViolation]:
        found: list[VarietyViolation] = []
        first, last = plan.slides[0], plan.slides[-1]
        if first.kind != OPENING_KIND:
            found.append(
                VarietyViolation(
                    slide_id=first.id, message=f"the first slide must have kind {OPENING_KIND}"
                )
            )
        if len(plan.slides) > 1 and last.kind not in CLOSING_KINDS:
            found.append(
                VarietyViolation(
                    slide_id=last.id,
                    message=(
                        f"the last slide must have one of the kinds {', '.join(CLOSING_KINDS)}; "
                        "add a closing slide or change the kind of this one"
                    ),
                )
            )
        return found
