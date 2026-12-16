import { EditorBar, EditorStatus } from "@/features/deck-editor/components/EditorBar";
import { EditorShell } from "@/features/deck-editor/components/EditorShell";
import { SlideList } from "@/features/deck-editor/components/SlideList";
import { SlideStage } from "@/features/deck-editor/components/SlideStage";
import { useDeckEditor } from "@/features/deck-editor/hooks/useDeckEditor";
import { useSlideFocus } from "@/features/deck-editor/hooks/useSlideFocus";
import { EDITOR_TEXTS } from "@/features/deck-editor/texts";
import { EmptyState, ErrorState, LoadingState } from "@/shared/ui";

/** Edit the built deck: slide list, the slide in a frame, and the bar of edits. */
interface DeckEditorProps {
  projectId: string;
  /** True while the assistant works on the deck. The editor shows it and takes no edit. */
  locked: boolean;
  /** Opens what adds a slide. */
  onAddSlide: (afterId: string | null) => void;
  /** A slide to show once the deck has it, such as one that was just added. */
  focusSlide: { id: string } | null;
  /** Shown before the slide title in the top bar, such as the button that folds the chat. */
  leading?: React.ReactNode;
}

export function DeckEditor({ projectId, locked, onAddSlide, focusSlide, leading }: DeckEditorProps): React.JSX.Element {
  const editor = useDeckEditor(projectId, locked);
  useSlideFocus(editor, focusSlide);
  const { deck, slide, query } = editor;
  if (query.isPending) return <LoadingState />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  if (!deck || !slide) return <EmptyState title={EDITOR_TEXTS.empty.title} hint={EDITOR_TEXTS.empty.body} />;
  const heading = EDITOR_TEXTS.slideLabel(slide.index + 1);
  return (
    <EditorShell leading={leading} heading={heading} status={<EditorStatus editor={editor} />} bar={<EditorBar editor={editor} />}
      rail={<SlideList projectId={projectId} deck={deck} current={editor.slideIndex} onPick={editor.selectSlide}
        disabled={locked || editor.saving || editor.aiBusy} onAdd={onAddSlide} />}
      stage={<SlideStage editor={editor} />} />
  );
}
