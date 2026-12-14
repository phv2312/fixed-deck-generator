import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";

import { EditorBar, EditorStatus } from "@/features/deck-editor/components/EditorBar";
import { SlideList } from "@/features/deck-editor/components/SlideList";
import { SlideStage } from "@/features/deck-editor/components/SlideStage";
import { useDeckEditor } from "@/features/deck-editor/hooks/useDeckEditor";
import { useSlideFocus } from "@/features/deck-editor/hooks/useSlideFocus";
import { EDITOR_TEXTS } from "@/features/deck-editor/texts";
import { EmptyState, ErrorState, LoadingState } from "@/shared/ui";

/** Edit the built deck: slide list, the slide with its element boxes, and a floating toolbar. */
interface DeckEditorProps {
  projectId: string;
  /** True while the assistant works on the deck. The editor shows it and takes no edit. */
  locked: boolean;
  /** Opens the chat sidebar. */
  onAskAi: () => void;
  /** Opens what adds a slide. */
  onAddSlide: (afterId: string | null) => void;
  /** A slide to show once the deck has it, such as one that was just added. */
  focusSlide: { id: string } | null;
  /** Shown before the slide title in the top bar, such as the button that folds the chat. */
  leading?: React.ReactNode;
}

export function DeckEditor({ projectId, locked, onAskAi, onAddSlide, focusSlide, leading }: DeckEditorProps): React.JSX.Element {
  const editor = useDeckEditor(projectId, locked);
  useSlideFocus(editor, focusSlide);
  const { deck, slide, query } = editor;
  if (query.isPending) return <LoadingState />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  if (!deck || !slide) return <EmptyState title={EDITOR_TEXTS.empty.title} hint={EDITOR_TEXTS.empty.body} />;
  const heading = EDITOR_TEXTS.slideLabel(slide.index + 1, slide.title);
  // On a wide screen the editor is one framed workspace that fills the pane: the slide rail and the
  // stage scroll on their own, and the page does not. The frame is the only border; the rail is tinted.
  return (
    <Box className="flex flex-col lg:h-full"
      sx={{ border: 1, borderColor: "divider", borderRadius: 2, bgcolor: "background.paper", overflow: "hidden" }}>
      <div className="flex min-w-0 items-center gap-2 px-3 py-2">
        {leading}
        <Typography variant="h3" component="h2" noWrap title={heading} sx={{ minWidth: 0, flex: 1 }}>{heading}</Typography>
        <EditorStatus editor={editor} />
      </div>
      <div className="flex flex-col gap-4 md:flex-row lg:min-h-0 lg:flex-1">
        <Box sx={{ p: 1, bgcolor: "background.default" }} className="md:flex-none lg:min-h-0">
          <SlideList projectId={projectId} deck={deck} current={editor.slideIndex} onPick={editor.selectSlide}
            disabled={locked || editor.saving || editor.aiBusy} onAdd={onAddSlide} />
        </Box>
        <div className="flex min-w-0 flex-1 flex-col gap-3 p-3 lg:min-h-0">
          <EditorBar editor={editor} onAskAi={onAskAi} />
          {/* The stage is sized from this box, so the whole slide fits without scrolling. */}
          <div className="flex justify-center lg:min-h-0 lg:flex-1 lg:items-start lg:[container-type:size]">
            <SlideStage projectId={projectId} deck={deck} slide={slide} editor={editor} />
          </div>
        </div>
      </div>
    </Box>
  );
}
