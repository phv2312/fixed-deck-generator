import {
  beginTextEdit, blockOf, changeTable, duplicateBlock, elementAt, kindOf, outerHtml, pathTo, rectOf,
  replaceElement, resolveUnit, sectionOf, serialize,
} from "@/features/deck-editor/slideDom";
import type { Path, Rect, TableOp, UnitKind } from "@/features/deck-editor/types";

/** The editing actions on the document of the slide frame. Each one changes the DOM and says if it did. */
export interface SlideDom {
  /** The outer HTML of the `<section>`, or null while the frame has not loaded. */
  html: () => string | null;
  /** The unit that a click on this node selects. */
  pathOf: (target: Element) => Path | null;
  kind: (path: Path | null) => UnitKind | null;
  /** The box of the unit, in slide units. */
  rect: (path: Path | null) => Rect | null;
  /** The path of the block that a delete or an AI edit takes. */
  blockPath: (path: Path) => Path;
  outer: (path: Path) => string | null;
  /** Put an HTML page of the slide in the place of the section. */
  restore: (html: string) => boolean;
  swap: (path: Path, html: string) => boolean;
  remove: (path: Path) => boolean;
  duplicate: (path: Path) => Path | null;
  table: (path: Path, op: TableOp) => boolean;
  startEdit: (path: Path, onDone: () => void) => boolean;
}

/** Select, edit, and serialize the `<section>` of the slide inside the frame. */
export function useSlideDom(doc: Document | null): SlideDom {
  const section = doc ? sectionOf(doc) : null;
  const at = (path: Path | null): Element | null => (section && path ? elementAt(section, path) : null);
  const block = (path: Path): Element | null => {
    const element = at(path);
    return section && element ? blockOf(section, element) : null;
  };
  return {
    html: () => (section ? serialize(section) : null),
    pathOf: (target) => {
      const unit = section ? resolveUnit(section, target) : null;
      return section && unit ? pathTo(section, unit) : null;
    },
    kind: (path) => {
      const element = at(path);
      return element && element !== section ? kindOf(element) : null;
    },
    rect: (path) => {
      const element = at(path);
      return element ? rectOf(element) : null;
    },
    blockPath: (path) => {
      const element = block(path);
      return section && element && path.length > 0 ? (pathTo(section, element) ?? path) : path;
    },
    outer: (path) => (section ? outerHtml(section, path) : null),
    restore: (html) => (section ? replaceElement(section, html) : false),
    swap: (path, html) => {
      const element = at(path);
      return element ? replaceElement(element, html) : false;
    },
    remove: (path) => {
      const element = block(path);
      if (!element || element === section) return false;
      element.remove();
      return true;
    },
    duplicate: (path) => {
      const element = block(path);
      return section && element && element !== section ? duplicateBlock(section, element) : null;
    },
    table: (path, op) => {
      const cell = at(path);
      return cell ? changeTable(cell, op) : false;
    },
    startEdit: (path, onDone) => {
      const element = at(path);
      return element ? beginTextEdit(element, onDone) : false;
    },
  };
}
