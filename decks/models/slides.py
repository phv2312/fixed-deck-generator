from collections.abc import Callable, Iterator
from typing import Literal, Self

from pydantic import BaseModel

from .elements import Element, Group, Image, Line, Polygon
from .plan import Plan
from .theme import FONT, THEMES, ThemeName

type ZMove = Literal["forward", "backward", "front", "back"]


class Slide(BaseModel):
    id: str = ""
    family: str
    kind: str
    elements: list[Element]

    @property
    def flat(self) -> list[Element]:
        return self._flatten(self.elements)

    @property
    def visual_ids(self) -> set[str]:
        found = (self._visual_id(e) for e in self.flat if isinstance(e, Image))
        return {v for v in found if v is not None}

    @staticmethod
    def _visual_id(image: Image) -> str | None:
        source = image.effective_source
        return source.id if source is not None and source.kind == "visual" else None

    def numbered(self, index: int) -> "Slide":
        counter = iter(range(1, 100_000))
        return self.model_copy(update={"elements": self._numbered(self.elements, index, counter)})

    def updated(self, element_id: str, changes: dict[str, object]) -> "Slide":
        return self.model_copy(
            update={"elements": self._updated(self.elements, element_id, changes)}
        )

    @staticmethod
    def _flatten(elements: list[Element]) -> list[Element]:
        flat: list[Element] = []
        for element in elements:
            flat.append(element)
            if isinstance(element, Group):
                flat.extend(Slide._flatten(element.children))
        return flat

    @staticmethod
    def _numbered(elements: list[Element], index: int, counter: Iterator[int]) -> list[Element]:
        out: list[Element] = []
        for element in elements:
            update: dict[str, object] = {"id": f"s{index}e{next(counter)}"}
            if isinstance(element, Group):
                update["children"] = Slide._numbered(element.children, index, counter)
            out.append(element.model_copy(update=update))
        return out

    @staticmethod
    def _updated(
        elements: list[Element], element_id: str, changes: dict[str, object]
    ) -> list[Element]:
        out: list[Element] = []
        for element in elements:
            if element.id == element_id:
                element = element.model_copy(update=changes)
            elif isinstance(element, Group):
                element = element.model_copy(
                    update={"children": Slide._updated(element.children, element_id, changes)}
                )
            out.append(element)
        return out

    def element(self, element_id: str) -> Element | None:
        return next((e for e in self.flat if e.id == element_id), None)

    def patched(self, element_id: str, changes: dict[str, object]) -> "Slide":
        element = self.element(element_id)
        if element is None:
            raise KeyError(element_id)
        changed = type(element).model_validate({**element.model_dump(), **changes})
        return self._replaced(element_id, lambda _: changed)

    def appended(self, element: Element) -> "Slide":
        return self.model_copy(update={"elements": [*self.elements, element]})

    def without(self, element_id: str) -> "Slide":
        return self.model_copy(update={"elements": self._without(self.elements, element_id)})

    def reordered(self, element_id: str, move: ZMove) -> "Slide":
        elements = list(self.elements)
        at = next((i for i, e in enumerate(elements) if e.id == element_id), None)
        if at is None:
            raise KeyError(element_id)
        target = {
            "forward": min(at + 1, len(elements) - 1),
            "backward": max(at - 1, 0),
            "front": len(elements) - 1,
            "back": 0,
        }[move]
        elements.insert(target, elements.pop(at))
        return self.model_copy(update={"elements": elements})

    def duplicated(self, element_id: str, new_id: str, offset: float = 16) -> "Slide":
        elements = list(self.elements)
        at = next((i for i, e in enumerate(elements) if e.id == element_id), None)
        if at is None:
            raise KeyError(element_id)
        elements.insert(at + 1, self._shifted(elements[at], new_id, offset))
        return self.model_copy(update={"elements": elements})

    def _replaced(self, element_id: str, change: Callable[[Element], Element]) -> "Slide":
        return self.model_copy(update={"elements": self._mapped(self.elements, element_id, change)})

    @staticmethod
    def _mapped(
        elements: list[Element], element_id: str, change: Callable[[Element], Element]
    ) -> list[Element]:
        out: list[Element] = []
        for element in elements:
            if element.id == element_id:
                element = change(element)
            elif isinstance(element, Group):
                children = Slide._mapped(element.children, element_id, change)
                element = element.model_copy(update={"children": children})
            out.append(element)
        return out

    @staticmethod
    def _without(elements: list[Element], element_id: str) -> list[Element]:
        out: list[Element] = []
        for element in elements:
            if element.id == element_id:
                continue
            if isinstance(element, Group):
                children = Slide._without(element.children, element_id)
                element = element.model_copy(update={"children": children})
            out.append(element)
        return out

    @staticmethod
    def _shifted(element: Element, new_id: str, offset: float) -> Element:
        match element:
            case Line():
                moved: dict[str, object] = {
                    "x1": element.x1 + offset,
                    "y1": element.y1 + offset,
                    "x2": element.x2 + offset,
                    "y2": element.y2 + offset,
                }
            case Polygon():
                moved = {"points": [(x + offset, y + offset) for x, y in element.points]}
            case Group():
                raise KeyError(element.id)
            case _:
                moved = {"x": element.x + offset, "y": element.y + offset}
        return element.model_copy(update={"id": new_id, **moved})


class Deck(BaseModel):
    """Output of stage 1 (deck.json), input to every renderer."""

    width: int = 1280
    height: int = 720
    unit: Literal["px"] = "px"
    revision: int = 0
    theme: ThemeName
    palette: dict[str, str]
    font: str
    slides: list[Slide]

    @classmethod
    def from_plan(cls, plan: Plan, slides: list[Slide], revision: int) -> Self:
        """A deck with the theme of ``plan``. The slides get their numbers."""
        return cls(
            revision=revision,
            theme=plan.effective_theme,
            palette=THEMES[plan.effective_theme],
            font=FONT,
            slides=[slide.numbered(number) for number, slide in enumerate(slides, 1)],
        )

    def index_of(self, slide_id: str) -> int | None:
        return next((i for i, s in enumerate(self.slides) if s.id == slide_id), None)

    def position_after(self, after_id: str | None) -> int | None:
        """The index for a new slide after ``after_id``, or at the end when it is ``None``.

        Return ``None`` when the deck has no slide ``after_id``.
        """
        if after_id is None:
            return len(self.slides)
        index = self.index_of(after_id)
        return None if index is None else index + 1

    def with_slide(self, index: int, slide: Slide) -> "Deck":
        slides = list(self.slides)
        slides[index] = slide
        return self.model_copy(update={"slides": slides})

    def with_slides(self, slides: list[Slide]) -> "Deck":
        numbered = [slide.numbered(i) for i, slide in enumerate(slides, 1)]
        return self.model_copy(update={"slides": numbered})

    @property
    def visual_ids(self) -> set[str]:
        return {v for slide in self.slides for v in slide.visual_ids}
