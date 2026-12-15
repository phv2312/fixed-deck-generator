import { HISTORY_LIMIT } from "@/features/deck-editor/constants";

/** The HTML of one slide before and after the present. */
export interface History {
  past: string[];
  future: string[];
}

/** The history of each slide, by slide id. */
export type Histories = Readonly<Record<string, History>>;

const EMPTY: History = { past: [], future: [] };

export function historyOf(histories: Histories, id: string | undefined): History {
  return (id !== undefined ? histories[id] : undefined) ?? EMPTY;
}

/** Remember the HTML from before an edit. A new edit drops the redo steps. */
export function record(histories: Histories, id: string, before: string): Histories {
  const past = [...historyOf(histories, id).past, before].slice(-HISTORY_LIMIT);
  return { ...histories, [id]: { past, future: [] } };
}

/** Go back one step from `current`. It returns the HTML to show, or null at the start. */
export function stepBack(histories: Histories, id: string, current: string): { histories: Histories; html: string } | null {
  const { past, future } = historyOf(histories, id);
  const html = past.at(-1);
  if (html === undefined) return null;
  return { html, histories: { ...histories, [id]: { past: past.slice(0, -1), future: [...future, current].slice(-HISTORY_LIMIT) } } };
}

/** Go forward one step from `current`. It returns the HTML to show, or null at the end. */
export function stepForward(histories: Histories, id: string, current: string): { histories: Histories; html: string } | null {
  const { past, future } = historyOf(histories, id);
  const html = future.at(-1);
  if (html === undefined) return null;
  return { html, histories: { ...histories, [id]: { past: [...past, current].slice(-HISTORY_LIMIT), future: future.slice(0, -1) } } };
}
