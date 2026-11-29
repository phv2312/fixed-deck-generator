from decks.agents.exceptions import (
    ChartSeriesCountError,
    DeckMissingError,
    ElementNotFoundError,
    FieldNotEditableError,
    SlideNotFoundError,
    StyleNotSupportedError,
)
from decks.agents.models import (
    ElementChange,
    ElementView,
    LayoutIssue,
    SlideLocation,
    SlideView,
    StylePatch,
    TableView,
    TextFitResult,
)
from decks.agents.repos import Repos
from decks.agents.services.checker import DeckChecker, TextMetrics
from decks.models.chart import ChartSpec
from decks.models.elements import Chart, Element, Image, ImageSource, Polygon, Shape, Table, Text
from decks.models.slides import Deck, Slide
from decks.table_layout import TableLayout

TEXT_FIELDS = frozenset(
    {"font_size", "bold", "italic", "underline", "color", "font_family", "align", "valign"}
)
FILL_FIELDS = frozenset({"fill", "stroke", "opacity"})
# What an AI edit may change. The box of an element is not in any set. The table height and the
# font follow the rows, because a table fits its rows.
TABLE_AI_FIELDS = frozenset(
    {
        "rows",
        "highlight_row",
        "col_widths",
        "align",
        "highlight_col",
        "h",
        "row_height",
        "font_size",
    }
)
CHART_AI_FIELDS = frozenset({"spec"})
IMAGE_AI_FIELDS = frozenset({"src", "source"})


class DeckEditor:
    """Read and change elements of the built deck."""

    def __init__(
        self,
        repos: Repos,
        checker: DeckChecker,
        *,
        metrics: TextMetrics | None = None,
        tables: TableLayout | None = None,
    ) -> None:
        self._repos = repos
        self._checker = checker
        self._metrics = metrics or TextMetrics()
        self._tables = tables or TableLayout(self._metrics)

    def read_slide(self, slide_id: str) -> SlideView:
        """Return a short view of every element of a slide."""
        slide = self._locate(slide_id).slide
        return SlideView(
            id=slide.id, kind=slide.kind, elements=[ElementView.of(e) for e in slide.flat]
        )

    def update_element(self, slide_id: str, element_id: str, patch: StylePatch) -> ElementChange:
        """Apply the style fields that are set. Raise when the element cannot take one."""
        location = self._locate(slide_id)
        deck, slide, index = location.deck, location.slide, location.index
        element = slide.element(element_id)
        if element is None:
            raise ElementNotFoundError(slide_id, element_id)
        changes = patch.model_dump(exclude_none=True)
        for name in changes:
            allowed = (
                TEXT_FIELDS
                if isinstance(element, Text)
                else FILL_FIELDS
                if isinstance(element, Shape | Polygon)
                else frozenset()
            )
            if name not in allowed:
                raise StyleNotSupportedError(element_id, element.type, name)
        return self._save(deck, slide, index, element_id, changes)

    def set_text(
        self, slide_id: str, element_id: str, text: str, *, autofit: bool = True
    ) -> TextFitResult:
        """Replace the text of an element. With ``autofit`` shrink the font until it fits."""
        location = self._locate(slide_id)
        deck, slide, index = location.deck, location.slide, location.index
        element = slide.element(element_id)
        if not isinstance(element, Text):
            raise ElementNotFoundError(slide_id, element_id)
        size = element.font_size
        fitted = self._metrics.fit_font_size(
            text, size, (element.w, element.h), bold=element.bold
        ).size
        overflow = fitted < size
        changes: dict[str, object] = {"text": text}
        if autofit and overflow:
            changes["font_size"] = fitted
        change = self._save(deck, slide, index, element_id, changes)
        final = changes.get("font_size", size)
        return TextFitResult(
            element=change.element,
            overflow=overflow,
            font_size=float(final) if isinstance(final, int | float) else size,
            suggested_font_size=fitted if overflow else None,
            issues=change.issues,
        )

    def set_table(self, slide_id: str, element_id: str, rows: list[list[str]]) -> ElementChange:
        """Replace the rows of a table. Rows and columns can be added or removed.

        The first row is the header when the table has one. The widths, the row height and the
        font are made again when the number of rows or columns changes.
        """
        location = self._locate(slide_id)
        deck, slide, index = location.deck, location.slide, location.index
        element = slide.element(element_id)
        if not isinstance(element, Table):
            raise ElementNotFoundError(slide_id, element_id)
        # Check the rows first: `_save` does not validate. The sized fields are cleared, because
        # they may not fit the new rows yet.
        unsized = {"col_widths": None, "align": None, "highlight_row": None, "highlight_col": None}
        Table.model_validate({**element.model_dump(), "rows": rows, **unsized})
        candidate = element.model_copy(update={"rows": rows})
        changes = {"rows": rows, **self._tables.layout_changes(element, candidate)}
        return self._save(deck, slide, index, element_id, changes)

    def element(self, slide_id: str, element_id: str) -> Element:
        """Return one element of a slide."""
        element = self._locate(slide_id).slide.element(element_id)
        if element is None:
            raise ElementNotFoundError(slide_id, element_id)
        return element

    def element_issues(self, slide_id: str, element_id: str) -> list[LayoutIssue]:
        """Return the layout issues of one element."""
        slide = self._locate(slide_id).slide
        return [i for i in self.check_slide(slide) if i.element_id == element_id]

    def read_table(self, slide_id: str, element_id: str) -> TableView:
        """Return the rows and the highlight of a table."""
        return TableView.of(self._table(self._locate(slide_id), element_id)[1])

    def insert_row(
        self, slide_id: str, element_id: str, index: int, cells: list[str]
    ) -> ElementChange:
        """Insert a row before row ``index``, counted over all rows, the header too."""
        location, table = self._table(self._locate(slide_id), element_id)
        return self._save_table(location, table, table.with_row_inserted(index, cells))

    def delete_row(self, slide_id: str, element_id: str, index: int) -> ElementChange:
        """Delete row ``index``, counted over all rows. The header cannot be deleted."""
        location, table = self._table(self._locate(slide_id), element_id)
        return self._save_table(location, table, table.with_row_deleted(index))

    def update_cell(
        self, slide_id: str, element_id: str, row: int, col: int, text: str
    ) -> ElementChange:
        """Replace the text of one cell."""
        location, table = self._table(self._locate(slide_id), element_id)
        return self._save_table(location, table, table.with_cell(row, col, text))

    def read_chart(self, slide_id: str, element_id: str) -> ChartSpec:
        """Return the spec of a chart."""
        return self._chart(self._locate(slide_id), element_id)[1].spec

    def set_chart(self, slide_id: str, element_id: str, spec: ChartSpec) -> ElementChange:
        """Replace the spec of a chart. A doughnut chart takes one series."""
        location, _ = self._chart(self._locate(slide_id), element_id)
        count = len(spec.named_series())
        if spec.type == "doughnut" and count > 1:
            raise ChartSeriesCountError(count)
        return self._save(
            location.deck,
            location.slide,
            location.index,
            element_id,
            {"spec": spec},
            allowed=CHART_AI_FIELDS,
        )

    def set_image(
        self, slide_id: str, element_id: str, src: str, source: ImageSource
    ) -> ElementChange:
        """Point an image at a new file and record where it came from."""
        location = self._locate(slide_id)
        if not isinstance(location.slide.element(element_id), Image):
            raise ElementNotFoundError(slide_id, element_id)
        return self._save(
            location.deck,
            location.slide,
            location.index,
            element_id,
            {"src": src, "source": source},
            allowed=IMAGE_AI_FIELDS,
        )

    def commit(self, deck: Deck, edited: Slide | None = None) -> int:
        """Save ``deck`` with the next revision and record it in the build state.

        ``edited`` is the slide that changed. Its build record is marked as edited. Return the
        new revision.
        """
        revision = deck.revision + 1
        self._repos.deck.save(deck.model_copy(update={"revision": revision}))
        state = self._repos.project.load_state()
        built = state.built.get(edited.id) if edited is not None else None
        if edited is not None and built is not None:
            marked = built.model_copy(update={"edited": True})
            state = state.model_copy(update={"built": {**state.built, edited.id: marked}})
        self._repos.project.save_state(state.model_copy(update={"deck_revision": revision}))
        return revision

    def check_slide(self, slide: Slide) -> list[LayoutIssue]:
        """Return the layout issues of ``slide``. The number check reads the plan."""
        plan = self._repos.plan.load()
        return self._checker.check_slide(slide, plan.slide(slide.id) if plan else None)

    def _locate(self, slide_id: str) -> SlideLocation:
        deck = self._repos.deck.load()
        if deck is None:
            raise DeckMissingError
        for index, slide in enumerate(deck.slides):
            if slide.id == slide_id:
                return SlideLocation(deck=deck, slide=slide, index=index)
        raise SlideNotFoundError(slide_id)

    def _table(self, location: SlideLocation, element_id: str) -> tuple[SlideLocation, Table]:
        element = location.slide.element(element_id)
        if not isinstance(element, Table):
            raise ElementNotFoundError(location.slide.id, element_id)
        return location, element

    def _chart(self, location: SlideLocation, element_id: str) -> tuple[SlideLocation, Chart]:
        element = location.slide.element(element_id)
        if not isinstance(element, Chart):
            raise ElementNotFoundError(location.slide.id, element_id)
        return location, element

    def _save_table(self, location: SlideLocation, before: Table, after: Table) -> ElementChange:
        """Save ``after``: the rows, the highlight, and the layout that its shape needs."""
        changes = {
            "rows": after.rows,
            "highlight_row": after.highlight_row,
            **self._tables.layout_changes(before, after),
        }
        return self._save(
            location.deck,
            location.slide,
            location.index,
            before.id,
            changes,
            allowed=TABLE_AI_FIELDS,
        )

    def _save(
        self,
        deck: Deck,
        slide: Slide,
        index: int,
        element_id: str,
        changes: dict[str, object],
        *,
        allowed: frozenset[str] | None = None,
    ) -> ElementChange:
        for name in changes:
            if allowed is not None and name not in allowed:
                raise FieldNotEditableError(element_id, name)
        updated = slide.updated(element_id, changes)
        slides = list(deck.slides)
        slides[index] = updated
        self.commit(deck.model_copy(update={"slides": slides}), updated)
        element = updated.element(element_id)
        if element is None:
            raise ElementNotFoundError(slide.id, element_id)
        plan = self._repos.plan.load()
        draft = plan.slide(slide.id) if plan else None
        return ElementChange(
            element=ElementView.of(element), issues=self._checker.check_slide(updated, draft)
        )
