import type { DeckTheme } from "@/shared/api";

export interface DeckSlide {
  id: string;
  /** The position in the deck. The API does not send it. */
  index: number;
}

export interface Deck {
  revision: number;
  theme: DeckTheme;
  slides: DeckSlide[];
}

/** The deck as the API sends it. */
export interface RawDeck {
  revision: number;
  theme: DeckTheme;
  slides: { id: string }[];
}

export type AddMode = "blank" | "duplicate" | "ai";

/** One edit of the deck. The hook adds the base revision. */
export type EditOp =
  | { kind: "save"; slide: number; html: string }
  | { kind: "add"; mode: AddMode; index: number; instruction?: string }
  | { kind: "move"; slide: number; to: number }
  | { kind: "remove"; slide: number };

/** The child indexes from the `<section>` of a slide to one of its elements. An empty path is the section. */
export type Path = readonly number[];

export type UnitKind = "text" | "cell" | "svg" | "img" | "box";

export type TableOp = "addRow" | "removeRow" | "addColumn" | "removeColumn";

/** A box on the slide, in slide units. */
export interface Rect {
  x: number;
  y: number;
  width: number;
  height: number;
}
