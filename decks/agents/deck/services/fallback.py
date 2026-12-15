from pydantic import BaseModel, ValidationError

from decks.agents.catalog import FALLBACK_KIND, SlideCatalog
from decks.agents.deck.models import FallbackResult
from decks.models.plan import PlannedSlide
from decks.models.slides import Slide

PICTURE_KIND = "figure"
MIN_CARDS, MAX_CARDS = 2, 6  # the size that the cards kind accepts
HEADING_WORDS = 4  # words of a card text that make its heading


class SlideFallback:
    def __init__(self, catalog: SlideCatalog) -> None:
        self._catalog = catalog

    def build(self, draft: PlannedSlide, *, cause: str = "") -> FallbackResult:
        for kind, spec in self._candidates(draft):
            slide = self._slide(draft, kind, spec)
            if slide is not None:
                reason = f" ({cause})" if cause else ""
                warnings = [f"slide {draft.id}: fell back to a plain {kind} slide{reason}"]
                lines = self.lines(draft)
                if kind == PICTURE_KIND and lines:
                    warnings.append(
                        f"slide {draft.id}: {len(lines)} text lines are not on the slide; "
                        "the picture should carry them"
                    )
                return FallbackResult(slide=slide, warnings=warnings)
        return FallbackResult(slide=None, warnings=[f"slide {draft.id}: could not be built"])

    def lines(self, draft: PlannedSlide) -> list[str]:
        content = draft.content
        lines = list(content.points)
        lines += [f"{item.label}: {item.value}" for item in content.items]
        lines += [" · ".join(row) for row in content.rows]
        lines += [f"{n}. {stage}" for n, stage in enumerate(content.stages, 1)]
        lines += [f"{s.name}: {', '.join(f'{v:g}' for v in s.values)}" for s in content.series]
        return lines

    def _candidates(self, draft: PlannedSlide) -> list[tuple[str, dict[str, object]]]:
        content = draft.content
        lines = self.lines(draft)
        candidates: list[tuple[str, dict[str, object]]] = []
        if content.image and PICTURE_KIND in self._catalog:
            candidates.append(
                (
                    PICTURE_KIND,
                    {
                        "title": draft.title,
                        "image": content.image,
                        "takeaway": content.summary or draft.title,
                        "caption": content.summary or draft.title,
                        "source": content.source,
                    },
                )
            )
        texts = [t for t in [content.summary, *lines, draft.purpose, draft.title] if t.strip()]
        texts = list(dict.fromkeys(texts))[:MAX_CARDS]
        while len(texts) < MIN_CARDS:
            texts.append(draft.title or "-")
        spec: dict[str, object] = {
            "title": draft.title,
            "takeaway": content.summary or draft.title,
            "cards": [{"heading": self._heading(text), "text": text} for text in texts],
        }
        candidates.append((FALLBACK_KIND, spec))
        return candidates

    @staticmethod
    def _heading(text: str) -> str:
        return " ".join(text.split()[:HEADING_WORDS]).rstrip(":,;.")

    def _slide(self, draft: PlannedSlide, kind: str, spec: dict[str, object]) -> Slide | None:
        builder = self._catalog.builder(kind)
        try:
            parsed: BaseModel = builder.SPEC.model_validate(spec)
            return Slide(
                id=draft.id,
                family=self._catalog.family_of(kind),
                kind=kind,
                elements=builder.build(parsed),
            )
        except (ValidationError, ValueError):
            return None


if __name__ == "__main__":
    from decks.models.plan import ContentBlock

    fallback = SlideFallback(SlideCatalog())

    draft = PlannedSlide(
        id="demo-draft",
        kind="cards",
        purpose="test",
        title="demo-title",
        content=ContentBlock(image="dummy-path.png"),
    )

    # Expected fallback to `figure` kind
    # Because of `image`
    result = fallback.build(draft)
    print(result.warnings)

    # Expected fallback to `cards` kind
    draft.content.image = None
    result = fallback.build(draft)
    print(result.warnings)
