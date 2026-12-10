import { EditorBar } from "@/features/deck-editor/components/EditorBar";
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
}

export function DeckEditor({ projectId, locked, onAskAi, onAddSlide, focusSlide }: DeckEditorProps): React.JSX.Element {
  const editor = useDeckEditor(projectId, locked);
  useSlideFocus(editor, focusSlide);
  const { deck, slide, query } = editor;
  if (query.isPending) return <LoadingState />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  if (!deck || !slide) return <EmptyState title={EDITOR_TEXTS.empty.title} hint={EDITOR_TEXTS.empty.body} />;
  // On a wide screen the editor fills the workspace, so the slide list scrolls on its own.
  return (
    <div className="flex flex-col gap-4 md:flex-row lg:h-full">
      <SlideList projectId={projectId} deck={deck} current={editor.slideIndex} onPick={editor.selectSlide}
        disabled={locked || editor.saving || editor.aiBusy} onAdd={onAddSlide} />
      <div className="flex min-w-0 flex-1 flex-col gap-4">
        <SlideStage projectId={projectId} deck={deck} slide={slide} editor={editor} />
        <div className="sticky bottom-4 z-10">
          <EditorBar editor={editor} onAskAi={onAskAi} />
        </div>
      </div>
    </div>
  );
}
