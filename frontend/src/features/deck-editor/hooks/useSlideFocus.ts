import { useState } from "react";

import type { DeckEditorState } from "@/features/deck-editor/hooks/useDeckEditor";

/**
 * Show the slide of a request once, as soon as the deck has it. Each request is a new object,
 * because a new slide can take the id of a deleted one.
 */
export function useSlideFocus(editor: DeckEditorState, request: { id: string } | null): void {
  const [shown, setShown] = useState<{ id: string } | null>(null);
  if (request === null || request === shown) return;
  const target = editor.deck?.slides.find((s) => s.id === request.id);
  if (!target) return;
  setShown(request);
  editor.selectSlide(target.index);
}
