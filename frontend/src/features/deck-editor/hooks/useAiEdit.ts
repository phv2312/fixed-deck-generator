import { STALE_CODE } from "@/features/deck-editor/constants";
import type { SlideDom } from "@/features/deck-editor/hooks/useSlideDom";
import { useAiEditSlide } from "@/features/deck-editor/queries";
import { EDITOR_TEXTS } from "@/features/deck-editor/texts";
import type { Path } from "@/features/deck-editor/types";
import { ApiError } from "@/shared/api";

/** The text of a failed AI edit. Code branches on the error code. */
function aiNoticeFor(error: unknown): string {
  if (!(error instanceof ApiError)) return EDITOR_TEXTS.ai.failed;
  if (error.code === STALE_CODE) return EDITOR_TEXTS.notice.stale;
  if (error.code === "TurnInProgressError") return EDITOR_TEXTS.notice.busy;
  return EDITOR_TEXTS.ai.failed;
}

export interface AiEditOptions {
  projectId: string;
  slideIndex: number;
  dom: SlideDom;
  /** The selected unit, or null for the whole slide. */
  path: Path | null;
  /** Record the change and save it. `before` is the HTML from before the change. */
  commit: (before: string) => Promise<void>;
}

export interface AiEdit {
  aiBusy: boolean;
  /** Edit the selected block, or the slide. It resolves to null, or to the text of the error. */
  aiEdit: (instruction: string) => Promise<string | null>;
}

/** The AI edit: send the HTML of the block with the instruction, then swap the block for the HTML that comes back. */
export function useAiEdit({ projectId, slideIndex, dom, path, commit }: AiEditOptions): AiEdit {
  const mutation = useAiEditSlide(projectId);
  const aiEdit = async (instruction: string): Promise<string | null> => {
    const target = dom.blockPath(path ?? []);
    const before = dom.html();
    const outerHtml = dom.outer(target);
    if (before === null || outerHtml === null) return EDITOR_TEXTS.ai.failed;
    try {
      const result = await mutation.mutateAsync({ slide: slideIndex, outerHtml, instruction });
      if (!dom.swap(target, result.outer_html)) return EDITOR_TEXTS.ai.failed;
      await commit(before);
      return null;
    } catch (error) {
      return aiNoticeFor(error);
    }
  };
  return { aiBusy: mutation.isPending, aiEdit };
}
