import { useState } from "react";

import type { Deck } from "@/features/deck-editor/types";

export interface FrameRevision {
  /** The key of the loaded page. A new key loads the page again. Null before the deck is known. */
  key: string | null;
  /** The editor saved this revision, so the page already shows it. */
  markSaved: (revision: number) => void;
  /** Load the page again, such as after a save failed. */
  reload: () => void;
}

/**
 * When the open page loads again. A save changes the deck revision, but the DOM already shows the edit,
 * so only a revision from another writer (the assistant, another tab) or a failed save loads the page.
 * `onExternal` runs when that happens.
 */
export function useFrameRevision(deck: Deck | undefined, onExternal: () => void): FrameRevision {
  const [state, setState] = useState<{ shown: number | null; own: number | null; reloads: number }>({ shown: null, own: null, reloads: 0 });
  if (deck && state.shown !== deck.revision && state.own !== deck.revision) {
    setState({ ...state, shown: deck.revision });
    onExternal();
  }
  return {
    key: state.shown === null ? null : `${state.shown}-${state.reloads}`,
    markSaved: (revision) => setState((s) => ({ ...s, own: revision })),
    reload: () => setState((s) => ({ ...s, reloads: s.reloads + 1 })),
  };
}
