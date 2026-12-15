import { INVALID_SLIDE_CODE, STALE_CODE } from "@/features/deck-editor/constants";
import { record, stepBack, stepForward } from "@/features/deck-editor/history";
import type { Histories } from "@/features/deck-editor/history";
import { useAiEdit } from "@/features/deck-editor/hooks/useAiEdit";
import type { SlideDom } from "@/features/deck-editor/hooks/useSlideDom";
import { removesCell } from "@/features/deck-editor/tableOps";
import { EDITOR_TEXTS } from "@/features/deck-editor/texts";
import type { Deck, DeckSlide, EditOp, Path, TableOp } from "@/features/deck-editor/types";
import { ApiError } from "@/shared/api";

function noticeFor(error: unknown): string {
  if (error instanceof ApiError && error.code === STALE_CODE) return EDITOR_TEXTS.notice.stale;
  if (error instanceof ApiError && error.code === "TurnInProgressError") return EDITOR_TEXTS.notice.busy;
  if (error instanceof ApiError && error.code === INVALID_SLIDE_CODE) return EDITOR_TEXTS.notice.invalid;
  return EDITOR_TEXTS.notice.failed;
}

export interface SlideEditsOptions {
  projectId: string;
  slide: DeckSlide | undefined;
  dom: SlideDom;
  path: Path | null;
  locked: boolean;
  histories: Histories;
  edit: (op: EditOp) => Promise<Deck>;
  setHistories: (update: (histories: Histories) => Histories) => void;
  setPath: (path: Path | null) => void;
  setEditingText: (editing: boolean) => void;
  setNotice: (notice: string | null) => void;
  /** Called with the revision that a save made, so the page is not loaded again. */
  onSaved: (revision: number) => void;
  /** Called when a save failed and the page must load again. */
  onFailed: () => void;
}

export interface SlideEdits {
  aiBusy: boolean;
  aiEdit: (instruction: string) => Promise<string | null>;
  startEdit: (target: Element) => void;
  undo: () => void;
  redo: () => void;
  remove: () => void;
  duplicate: () => void;
  table: (op: TableOp) => void;
}

/** The edits of the open slide. Each one changes the DOM first, then records the undo step and saves the HTML. */
export function useSlideEdits(options: SlideEditsOptions): SlideEdits {
  const { projectId, slide, dom, path, locked, histories, edit, setHistories, setPath, setEditingText, setNotice } = options;
  const slideIndex = slide?.index ?? 0;

  const save = async (html: string): Promise<void> => {
    try {
      options.onSaved((await edit({ kind: "save", slide: slideIndex, html })).revision);
      setNotice(null);
    } catch (error) {
      // The server rolled back, so show the saved page again.
      setNotice(noticeFor(error));
      setPath(null);
      setHistories(() => ({}));
      options.onFailed();
    }
  };

  const commit = async (before: string): Promise<void> => {
    const after = dom.html();
    if (after === null || after === before || !slide) return;
    setHistories((h) => record(h, slide.id, before));
    await save(after);
  };

  const ai = useAiEdit({ projectId, slideIndex, dom, path, commit });
  const frozen = locked || ai.aiBusy;

  /** Run a change of the DOM. It returns the new selection, null to clear it, or undefined when nothing changed. */
  const apply = (change: () => Path | null | undefined): void => {
    const before = dom.html();
    if (frozen || before === null) return;
    const next = change();
    if (next === undefined) return;
    setPath(next);
    void commit(before);
  };

  const travel = (step: typeof stepBack): void => {
    const current = dom.html();
    const moved = slide && current !== null && !frozen ? step(histories, slide.id, current) : null;
    if (!moved || !dom.restore(moved.html)) return;
    setHistories(() => moved.histories);
    setPath(null);
    void save(moved.html);
  };

  const startEdit = (target: Element): void => {
    const unit = dom.pathOf(target);
    const before = dom.html();
    const kind = dom.kind(unit);
    if (frozen || !unit || before === null || (kind !== "text" && kind !== "cell")) return;
    setPath(unit);
    setEditingText(dom.startEdit(unit, () => {
      setEditingText(false);
      void commit(before);
    }));
  };

  return {
    aiBusy: ai.aiBusy,
    aiEdit: ai.aiEdit,
    startEdit,
    undo: () => travel(stepBack),
    redo: () => travel(stepForward),
    remove: () => apply(() => (path && dom.remove(path) ? null : undefined)),
    duplicate: () => apply(() => (path ? (dom.duplicate(path) ?? undefined) : undefined)),
    table: (op) => apply(() => (path && dom.table(path, op) ? (removesCell(op) ? null : path) : undefined)),
  };
}
