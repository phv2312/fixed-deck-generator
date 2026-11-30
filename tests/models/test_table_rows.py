import pytest
from pydantic import ValidationError

from decks.models.elements import MAX_TABLE_ROWS, Table
from decks.models.exceptions import TableHeaderRowError, TableRowIndexError, TableRowWidthError

BOX = {"x": 0, "y": 0, "w": 100, "h": 100}


def table(rows: int = 4, **fields: object) -> Table:
    """A table with a header and ``rows - 1`` body rows of two cells."""
    cells = [[f"r{i}", f"c{i}"] for i in range(rows)]
    return Table(rows=cells, **BOX, **fields)  # ty: ignore[invalid-argument-type]


def test_insert_above_the_highlight_moves_it_down() -> None:
    """Test that the highlight stays on the same row when a row goes above it."""
    inserted = table(highlight_row=1).with_row_inserted(1, ["new", "x"])

    assert inserted.rows[1] == ["new", "x"]
    assert inserted.highlight_row == 2
    assert inserted.rows[inserted.highlight_row + 1] == ["r2", "c2"]


def test_insert_below_the_highlight_keeps_it() -> None:
    """Test that a row below the highlight does not move it."""
    assert table(highlight_row=0).with_row_inserted(3, ["n", "n"]).highlight_row == 0


def test_insert_at_the_end_adds_the_last_row() -> None:
    """Test that an index equal to the row count appends."""
    assert table().with_row_inserted(4, ["n", "n"]).rows[-1] == ["n", "n"]


def test_delete_the_highlighted_row_clears_it() -> None:
    """Test that the highlight is dropped with its row."""
    assert table(highlight_row=1).with_row_deleted(2).highlight_row is None


def test_delete_above_the_highlight_moves_it_up() -> None:
    """Test that the highlight follows its row up."""
    deleted = table(highlight_row=2).with_row_deleted(1)

    assert deleted.highlight_row == 1
    assert deleted.rows[deleted.highlight_row + 1] == ["r3", "c3"]


def test_without_a_header_the_index_counts_from_the_first_row() -> None:
    """Test that a table without a header may lose or gain its first row."""
    plain = table(header=False, highlight_row=1)

    assert plain.with_row_deleted(0).highlight_row == 0
    assert plain.with_row_inserted(0, ["n", "n"]).highlight_row == 2


def test_the_header_is_kept() -> None:
    """Test that the header is not deleted and no row goes before it."""
    with pytest.raises(TableHeaderRowError):
        table().with_row_deleted(0)
    with pytest.raises(TableHeaderRowError):
        table().with_row_inserted(0, ["n", "n"])


def test_an_index_outside_the_rows_is_refused() -> None:
    """Test that a bad row index is an error that says the range."""
    with pytest.raises(TableRowIndexError, match=r"outside 0\.\.4"):
        table().with_row_inserted(5, ["n", "n"])
    with pytest.raises(TableRowIndexError, match=r"outside 0\.\.3"):
        table().with_row_deleted(4)


def test_the_last_row_cannot_be_deleted() -> None:
    """Test that a table keeps one row."""
    with pytest.raises(ValidationError, match="needs 1 to"):
        table(1, header=False).with_row_deleted(0)


def test_too_many_rows_are_refused() -> None:
    """Test that the row limit holds for an insert."""
    with pytest.raises(ValidationError, match="needs 1 to"):
        table(MAX_TABLE_ROWS).with_row_inserted(1, ["n", "n"])


def test_a_row_needs_one_cell_for_each_column() -> None:
    """Test that a short row is refused."""
    with pytest.raises(ValidationError, match=str(TableRowWidthError(2))):
        table().with_row_inserted(1, ["only one"])


def test_cell_edit_changes_one_cell() -> None:
    """Test that only the chosen cell changes."""
    edited = table().with_cell(2, 1, "new")

    assert edited.rows[2] == ["r2", "new"]
    assert edited.rows[1] == ["r1", "c1"]
