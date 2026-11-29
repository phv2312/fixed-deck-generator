import { useRef, useState } from "react";

import { STALE_CODE } from "@/features/deck-editor/constants";
import { EDITOR_TEXTS } from "@/features/deck-editor/texts";
import type { EditOp, EditResult, LayoutIssue } from "@/features/deck-editor/types";
import { ApiError } from "@/shared/api";

/** The text of a failed AI edit. Code branches on the error code. */
function aiNoticeFor(error: unknown): string {
  if (!(error instanceof ApiError)) return EDITOR_TEXTS.ai.failed;
  if (error.code === STALE_CODE) return EDITOR_TEXTS.notice.stale;
  if (error.code === "TurnInProgressError") return EDITOR_TEXTS.notice.busy;
  if (error.code === "ElementNotEditableError") return EDITOR_TEXTS.ai.notEditable;
  return EDITOR_TEXTS.ai.failed;
}

export interface AiEditOptions {
  edit: (op: EditOp) => Promise<EditResult | undefined>;
  selectedId: string | null;
  slideIndex: number;
  locked: boolean;
  setIssues: (issues: LayoutIssue[]) => void;
}

export interface AiEdit {
  aiBusy: boolean;
  /** Read by the other edits, so one that starts in the same tick sees the lock. */
  aiBusyRef: React.RefObject<boolean>;
  /** Edit the selected element with AI. It resolves to null, or to the text of the error. */
  aiEdit: (instruction: string) => Promise<string | null>;
}

/** The AI edit of one element. While it runs, every other edit is off. */
export function useAiEdit({ edit, selectedId, slideIndex, locked, setIssues }: AiEditOptions): AiEdit {
  const [aiBusy, setAiBusy] = useState(false);
  const aiBusyRef = useRef(false);
  const aiEdit = async (instruction: string): Promise<string | null> => {
    if (!selectedId || locked || aiBusyRef.current) return EDITOR_TEXTS.notice.busy;
    aiBusyRef.current = true;
    setAiBusy(true);
    try {
      const result = await edit({ kind: "aiEdit", slide: slideIndex, elementId: selectedId, instruction });
      if (result) setIssues(result.issues);
      return null;
    } catch (error) {
      return aiNoticeFor(error);
    } finally {
      aiBusyRef.current = false;
      setAiBusy(false);
    }
  };
  return { aiBusy, aiBusyRef, aiEdit };
}
