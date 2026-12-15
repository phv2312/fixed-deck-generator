import type { TableOp } from "@/features/deck-editor/types";

function blank(node: Node): Node {
  const copy = node.cloneNode(true);
  copy.textContent = "";
  return copy;
}

function addRow(row: Element): boolean {
  const copy = row.cloneNode(true);
  for (const cell of Array.from(copy.childNodes)) cell.textContent = "";
  row.after(copy);
  return true;
}

function removeRow(row: Element, table: Element): boolean {
  if (table.querySelectorAll("tr").length < 2) return false;
  row.remove();
  return true;
}

function addColumn(rows: Element[], at: number): boolean {
  for (const row of rows) {
    const cell = row.children.item(at);
    if (cell) cell.after(blank(cell));
  }
  return true;
}

function removeColumn(rows: Element[], at: number): boolean {
  if (rows.every((row) => row.children.length < 2)) return false;
  for (const row of rows) row.children.item(at)?.remove();
  return true;
}

/** Change the table of a cell. It returns false when the change would empty the table. */
export function applyTableOp(cell: Element, op: TableOp): boolean {
  const row = cell.closest("tr");
  const table = cell.closest("table");
  if (!row || !table) return false;
  const rows = Array.from(table.querySelectorAll("tr"));
  const at = Array.from(row.children).indexOf(cell);
  if (op === "addRow") return addRow(row);
  if (op === "removeRow") return removeRow(row, table);
  return op === "addColumn" ? addColumn(rows, at) : removeColumn(rows, at);
}

/** An operation that removes the selected cell. The selection ends. */
export function removesCell(op: TableOp): boolean {
  return op === "removeRow" || op === "removeColumn";
}
