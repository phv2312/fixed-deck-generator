import { useState } from "react";

import { historyOf } from "@/features/deck-editor/history";
import type { Histories } from "@/features/deck-editor/history";
import { slideHtmlUrl } from "@/features/deck-editor/api";
import { useFrameRevision } from "@/features/deck-editor/hooks/useFrameRevision";
import { useSlideEdits } from "@/features/deck-editor/hooks/useSlideEdits";
import { useSlideDom } from "@/features/deck-editor/hooks/useSlideDom";
import type { SlideDom } from "@/features/deck-editor/hooks/useSlideDom";
import { useDeck, useEditDeck } from "@/features/deck-editor/queries";
import type { Deck, DeckSlide, Path, TableOp, UnitKind } from "@/features/deck-editor/types";

export interface DeckEditorState {
  projectId: string;
  deck: Deck | undefined;
  query: ReturnType<typeof useDeck>;
  slide: DeckSlide | undefined;
  slideIndex: number;
  /** The page of the open slide. It changes when the page must load again, not after each save. */
  frameSrc: string | null;
  dom: SlideDom;
  /** The selected unit, as child indexes from the section. */
  path: Path | null;
  kind: UnitKind | null;
  /** The unit under the mouse. */
  hoverPath: Path | null;
  editingText: boolean;
  notice: string | null;
  saving: boolean;
  /** True while the AI edits the slide. Every other edit is off. */
  aiBusy: boolean;
  /** True while the assistant works on the deck. Every edit is off. */
  locked: boolean;
  canUndo: boolean;
  canRedo: boolean;
  selectSlide: (index: number) => void;
  onDocument: (doc: Document | null) => void;
  pick: (target: Element) => void;
  hover: (target: Element | null) => void;
  startEdit: (target: Element) => void;
  onKey: (event: KeyboardEvent) => void;
  undo: () => void;
  redo: () => void;
  remove: () => void;
  duplicate: () => void;
  table: (op: TableOp) => void;
  dismissNotice: () => void;
  aiEdit: (instruction: string) => Promise<string | null>;
}

function frameSrcOf(projectId: string, slide: DeckSlide | undefined, key: string | null): string | null {
  return slide && key !== null ? slideHtmlUrl(projectId, slide.index, key) : null;
}

function isDeleteKey(event: KeyboardEvent): boolean {
  return event.key === "Delete" || event.key === "Backspace";
}

/** The state and the actions of the editor. Every edit changes the DOM of the slide, then saves its HTML. */
export function useDeckEditor(projectId: string, locked: boolean): DeckEditorState {
  const query = useDeck(projectId);
  const { edit, isPending } = useEditDeck(projectId);
  const [slideIndex, setSlideIndex] = useState(0);
  const [doc, setDoc] = useState<Document | null>(null);
  const [path, setPath] = useState<Path | null>(null);
  const [hoverPath, setHoverPath] = useState<Path | null>(null);
  const [editingText, setEditingText] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [histories, setHistories] = useState<Histories>({});
  const deck = query.data;
  if (deck && deck.slides.length > 0 && slideIndex >= deck.slides.length) setSlideIndex(deck.slides.length - 1);
  const frame = useFrameRevision(deck, () => setHistories({}));
  const slide = deck?.slides[slideIndex];
  const dom = useSlideDom(doc);
  const history = historyOf(histories, slide?.id);

  const edits = useSlideEdits({
    projectId, slide, dom, path, locked, histories, edit, setHistories, setPath, setEditingText, setNotice,
    onSaved: frame.markSaved,
    onFailed: () => {
      setDoc(null);
      frame.reload();
    },
  });
  const frozen = locked || edits.aiBusy;

  return {
    projectId, deck, query, slide, slideIndex, dom, path, hoverPath, notice, locked, editingText, aiBusy: edits.aiBusy,
    frameSrc: frameSrcOf(projectId, slide, frame.key),
    kind: dom.kind(path),
    saving: isPending,
    canUndo: history.past.length > 0 && !frozen,
    canRedo: history.future.length > 0 && !frozen,
    selectSlide: (index) => {
      setSlideIndex(index);
      setDoc(null);
      setPath(null);
      setHoverPath(null);
    },
    onDocument: (next) => {
      setDoc(next);
      setPath(null);
      setEditingText(false);
    },
    pick: (target) => {
      if (!frozen && !editingText) setPath(dom.pathOf(target));
    },
    onKey: (event) => {
      if (editingText || !path || !isDeleteKey(event)) return;
      event.preventDefault();
      edits.remove();
    },
    hover: (target) => setHoverPath(target ? dom.pathOf(target) : null),
    dismissNotice: () => setNotice(null),
    // A click inside the text that is in edit must not start a second edit.
    startEdit: (target) => (editingText ? undefined : edits.startEdit(target)),
    undo: edits.undo, redo: edits.redo, remove: edits.remove,
    duplicate: edits.duplicate, table: edits.table, aiEdit: edits.aiEdit,
  };
}
