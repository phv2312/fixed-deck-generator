import { DUPLICATE_OFFSET, SECTION_SELECTOR, SLIDE_UNIT } from "@/features/deck-editor/constants";
import { applyTableOp } from "@/features/deck-editor/tableOps";
import type { Path, Rect, TableOp, UnitKind } from "@/features/deck-editor/types";

/** The document of the frame has its own classes, so `instanceof` does not work on its nodes. */
export function isElement(node: unknown): node is Element {
  return typeof node === "object" && node !== null && "closest" in node;
}

function hasStyle(element: Element): element is HTMLElement {
  return "style" in element;
}

export function sectionOf(doc: Document): Element | null {
  return doc.querySelector(SECTION_SELECTOR);
}

export function elementAt(section: Element, path: Path): Element | null {
  let node: Element | null = section;
  for (const index of path) {
    node = node.children.item(index);
    if (!node) return null;
  }
  return node;
}

export function pathTo(section: Element, element: Element): Path | null {
  const path: number[] = [];
  for (let node: Element = element; node !== section; ) {
    const parent: Element | null = node.parentElement;
    if (!parent) return null;
    path.unshift(Array.from(parent.children).indexOf(node));
    node = parent;
  }
  return path;
}

/** The outer HTML of the section, as the server stores it: without the marks of the editor. */
export function serialize(section: Element): string {
  const copy = section.cloneNode(true);
  if (!isElement(copy)) return section.outerHTML;
  copy.removeAttribute("contenteditable");
  for (const marked of Array.from(copy.querySelectorAll("[contenteditable]"))) marked.removeAttribute("contenteditable");
  return copy.outerHTML;
}

export function outerHtml(section: Element, path: Path): string | null {
  const element = elementAt(section, path);
  return element ? serialize(element) : null;
}

function outerSvg(element: Element, section: Element): Element | null {
  let found: Element | null = null;
  for (let node = element.closest("svg"); node && section.contains(node); node = node.parentElement?.closest("svg") ?? null) {
    found = node;
  }
  return found;
}

/** The unit that a click on `target` selects: a cell, a picture, a drawing, or a box. */
export function resolveUnit(section: Element, target: Element): Element | null {
  if (target === section || !section.contains(target)) return null;
  const cell = target.closest("td, th");
  if (cell) return cell;
  const svg = outerSvg(target, section);
  if (svg) return svg;
  const image = target.closest("img");
  if (image) return image;
  const box = target.closest(".abs");
  if (box && section.contains(box)) return box;
  return Array.from(section.children).find((child) => child.contains(target)) ?? null;
}

export function kindOf(element: Element): UnitKind {
  if (element.matches("td, th")) return "cell";
  if (element.localName === "svg") return "svg";
  if (element.localName === "img") return "img";
  const plain = !element.querySelector("svg, img, table");
  return plain && (element.textContent ?? "").trim() !== "" ? "text" : "box";
}

/** The element that a delete or a duplicate takes: the box that holds the unit alone, or the unit. */
export function blockOf(section: Element, element: Element): Element {
  const kind = kindOf(element);
  if (kind === "text" || kind === "box") return element;
  const holder = kind === "cell" ? element.closest("table") : element;
  const parent = holder?.parentElement;
  const boxed = parent && parent !== section && parent.classList.contains("abs") && parent.children.length === 1;
  return boxed ? parent : (holder ?? element);
}

export function rectOf(element: Element): Rect {
  const { x, y, width, height } = element.getBoundingClientRect();
  return { x, y, width, height };
}

/** Put the HTML in the place of an element. It returns false when the HTML holds no element. */
export function replaceElement(element: Element, html: string): boolean {
  const template = element.ownerDocument.createElement("template");
  template.innerHTML = html.trim();
  const next = template.content.firstElementChild;
  if (!next) return false;
  element.replaceWith(next);
  return true;
}

function shift(element: HTMLElement, property: "left" | "top"): void {
  const value = Number.parseFloat(element.style[property]);
  if (!Number.isNaN(value)) element.style[property] = `${value + DUPLICATE_OFFSET}${SLIDE_UNIT}`;
}

/** Copy a block next to the source, a little off, so both can be seen. */
export function duplicateBlock(section: Element, block: Element): Path | null {
  const copy = block.cloneNode(true);
  if (!isElement(copy)) return null;
  copy.removeAttribute("id");
  if (hasStyle(copy)) {
    shift(copy, "left");
    shift(copy, "top");
  }
  block.after(copy);
  return pathTo(section, copy);
}

export function changeTable(cell: Element, op: TableOp): boolean {
  return applyTableOp(cell, op);
}

/** Insert plain text at the caret. A paste keeps no markup. */
function pasteText(doc: Document, text: string): void {
  const selection = doc.getSelection();
  if (!selection || selection.rangeCount === 0) return;
  const range = selection.getRangeAt(0);
  const node = doc.createTextNode(text);
  range.deleteContents();
  range.insertNode(node);
  range.setStartAfter(node);
  range.collapse(true);
  selection.removeAllRanges();
  selection.addRange(range);
}

/** Make an element editable in place. `onDone` runs once, when the focus leaves or Escape is pressed. */
export function beginTextEdit(element: Element, onDone: () => void): boolean {
  if (!hasStyle(element)) return false;
  const doc = element.ownerDocument;
  const onPaste = (event: ClipboardEvent): void => {
    event.preventDefault();
    pasteText(doc, event.clipboardData?.getData("text/plain") ?? "");
  };
  const onKey = (event: KeyboardEvent): void => {
    if (event.key === "Escape") element.blur();
  };
  const finish = (): void => {
    element.removeEventListener("paste", onPaste);
    element.removeEventListener("keydown", onKey);
    element.removeAttribute("contenteditable");
    onDone();
  };
  element.setAttribute("contenteditable", "true");
  element.addEventListener("paste", onPaste);
  element.addEventListener("keydown", onKey);
  element.addEventListener("blur", finish, { once: true });
  element.focus();
  return true;
}
