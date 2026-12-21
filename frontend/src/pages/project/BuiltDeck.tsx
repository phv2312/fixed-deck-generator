import { useState } from "react";

import { AddSlideDialog, DeckEditor, useDeck } from "@/features/deck-editor";
import { PublishButton } from "@/features/publish";

interface BuiltDeckProps {
  projectId: string;
  locked: boolean;
  chatToggle: React.ReactNode;
  /** A review can leave a question for the user. */
  onAsked: () => void;
}

/** The deck editor with the dialog that adds slides to it. */
export function BuiltDeck({ projectId, locked, chatToggle, onAsked }: BuiltDeckProps): React.JSX.Element {
  const [insert, setInsert] = useState<{ afterId: string | null } | null>(null);
  const [added, setAdded] = useState<{ id: string } | null>(null);
  const deck = useDeck(projectId).data;
  return (
    <>
      <div className="flex justify-end">
        <PublishButton projectId={projectId} slideIds={deck?.slides.map((s) => s.id) ?? []} locked={locked} onReviewed={onAsked} />
      </div>
      <div className="min-h-0 flex-1">
        <DeckEditor projectId={projectId} locked={locked} leading={chatToggle} focusSlide={added}
          onAddSlide={(afterId) => setInsert({ afterId })} />
      </div>
      {insert && deck ? (
        <AddSlideDialog
          projectId={projectId}
          index={insert.afterId === null ? deck.slides.length : deck.slides.findIndex((s) => s.id === insert.afterId) + 1}
          canDuplicate={deck.slides.length > 0}
          onClose={() => setInsert(null)}
          onAdded={(slideId) => {
            setAdded({ id: slideId });
            setInsert(null);
            onAsked();
          }}
        />
      ) : null}
    </>
  );
}
