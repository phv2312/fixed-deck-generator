from decks.agents.exceptions import (
    ChartSeriesCountError,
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
from decks.agents.services.revisions import DeckRevisions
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
        revisions: DeckRevisions | None = None,
    ) -> None:
        self._repos = repos
        self._checker = checker
        self._revisions = revisions or DeckRevisions(repos)
        self._metrics = metrics or TextMetrics()
        self._tables = tables or TableLayout(self._metrics)

    async def read_slide(self, slide_id: str) -> SlideView:
        """Return a short view of every element of a slide."""
        slide = (await self._locate(slide_id)).slide
        return SlideView(
            id=slide.id, kind=slide.kind, elements=[ElementView.of(e) for e in slide.flat]
        )

    async def update_element(
        self, slide_id: str, element_id: str, patch: StylePatch
    ) -> ElementChange:
        """Apply the style fields that are set. Raise when the element cannot take one."""
        location = await self._locate(slide_id)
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
        return await self._save(deck, slide, index, element_id, changes)

    async def set_text(
        self, slide_id: str, element_id: str, text: str, *, autofit: bool = True
    ) -> TextFitResult:
        """Replace the text of an element. With ``autofit`` shrink the font until it fits."""
        location = await self._locate(slide_id)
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
        change = await self._save(deck, slide, index, element_id, changes)
        final = changes.get("font_size", size)
        return TextFitResult(
            element=change.element,
            overflow=overflow,
            font_size=float(final) if isinstance(final, int | float) else size,
            suggested_font_size=fitted if overflow else None,
            issues=change.issues,
        )

    async def set_table(
        self, slide_id: str, element_id: str, rows: list[list[str]]
    ) -> ElementChange:
        """Replace the rows of a table. Rows and columns can be added or removed.

        The first row is the header when the table has one. The widths, the row height and the
        font are made again when the number of rows or columns changes.
        """
        location = await self._locate(slide_id)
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
        return await self._save(deck, slide, index, element_id, changes)

    async def element(self, slide_id: str, element_id: str) -> Element:
        """Return one element of a slide."""
        element = (await self._locate(slide_id)).slide.element(element_id)
        if element is None:
            raise ElementNotFoundError(slide_id, element_id)
        return element

    async def element_issues(self, slide_id: str, element_id: str) -> list[LayoutIssue]:
        """Return the layout issues of one element."""
        slide = (await self._locate(slide_id)).slide
        return [i for i in await self.check_slide(slide) if i.element_id == element_id]

    async def read_table(self, slide_id: str, element_id: str) -> TableView:
        """Return the rows and the highlight of a table."""
        return TableView.of(self._table(await self._locate(slide_id), element_id)[1])

    async def insert_row(
        self, slide_id: str, element_id: str, index: int, cells: list[str]
    ) -> ElementChange:
        """Insert a row before row ``index``, counted over all rows, the header too."""
        location, table = self._table(await self._locate(slide_id), element_id)
        return await self._save_table(location, table, table.with_row_inserted(index, cells))

    async def delete_row(self, slide_id: str, element_id: str, index: int) -> ElementChange:
        """Delete row ``index``, counted over all rows. The header cannot be deleted."""
        location, table = self._table(await self._locate(slide_id), element_id)
        return await self._save_table(location, table, table.with_row_deleted(index))

    async def update_cell(
        self, slide_id: str, element_id: str, row: int, col: int, text: str
    ) -> ElementChange:
        """Replace the text of one cell."""
        location, table = self._table(await self._locate(slide_id), element_id)
        return await self._save_table(location, table, table.with_cell(row, col, text))

    async def read_chart(self, slide_id: str, element_id: str) -> ChartSpec:
        """Return the spec of a chart."""
        return self._chart(await self._locate(slide_id), element_id)[1].spec

    async def set_chart(self, slide_id: str, element_id: str, spec: ChartSpec) -> ElementChange:
        """Replace the spec of a chart. A doughnut chart takes one series."""
        location, _ = self._chart(await self._locate(slide_id), element_id)
        count = len(spec.named_series())
        if spec.type == "doughnut" and count > 1:
            raise ChartSeriesCountError(count)
        return await self._save(
            location.deck,
            location.slide,
            location.index,
            element_id,
            {"spec": spec},
            allowed=CHART_AI_FIELDS,
        )

    async def set_image(
        self, slide_id: str, element_id: str, src: str, source: ImageSource
    ) -> ElementChange:
        """Point an image at a new file and record where it came from."""
        location = await self._locate(slide_id)
        if not isinstance(location.slide.element(element_id), Image):
            raise ElementNotFoundError(slide_id, element_id)
        return await self._save(
            location.deck,
            location.slide,
            location.index,
            element_id,
            {"src": src, "source": source},
            allowed=IMAGE_AI_FIELDS,
        )

    async def check_slide(self, slide: Slide) -> list[LayoutIssue]:
        """Return the layout issues of ``slide``. The number check reads the plan."""
        plan = await self._repos.plan.load()
        return self._checker.check_slide(slide, plan.slide(slide.id) if plan else None)

    async def _locate(self, slide_id: str) -> SlideLocation:
        deck = await self._revisions.load()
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

    async def _save_table(
        self, location: SlideLocation, before: Table, after: Table
    ) -> ElementChange:
        """Save ``after``: the rows, the highlight, and the layout that its shape needs."""
        changes = {
            "rows": after.rows,
            "highlight_row": after.highlight_row,
            **self._tables.layout_changes(before, after),
        }
        return await self._save(
            location.deck,
            location.slide,
            location.index,
            before.id,
            changes,
            allowed=TABLE_AI_FIELDS,
        )

    async def _save(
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
        await self._revisions.commit(deck.with_slide(index, updated), edited=updated.id)
        element = updated.element(element_id)
        if element is None:
            raise ElementNotFoundError(slide.id, element_id)
        plan = await self._repos.plan.load()
        draft = plan.slide(slide.id) if plan else None
        return ElementChange(
            element=ElementView.of(element), issues=self._checker.check_slide(updated, draft)
        )
