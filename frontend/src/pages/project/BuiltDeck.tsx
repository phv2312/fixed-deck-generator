import { useState } from "react";

import { DeckEditor, useDeck, useRefreshDeck } from "@/features/deck-editor";
import { TemplateDialog } from "@/features/template-library";

interface BuiltDeckProps {
  projectId: string;
  locked: boolean;
  onAskAi: () => void;
  chatToggle: React.ReactNode;
}

/** The deck editor with the template library that adds slides to it. */
export function BuiltDeck({ projectId, locked, onAskAi, chatToggle }: BuiltDeckProps): React.JSX.Element {
  const [insert, setInsert] = useState<{ afterId: string | null } | null>(null);
  const [added, setAdded] = useState<{ id: string } | null>(null);
  const refresh = useRefreshDeck(projectId);
  const deck = useDeck(projectId).data;
  return (
    <>
      <DeckEditor projectId={projectId} locked={locked} onAskAi={onAskAi} leading={chatToggle} focusSlide={added}
        onAddSlide={(afterId) => setInsert({ afterId })} />
      {insert && deck ? (
        <TemplateDialog
          projectId={projectId}
          // The loaded deck, so a second try works after the deck changed elsewhere.
          target={{ ...insert, revision: deck.revision, theme: deck.theme, width: deck.width, height: deck.height }}
          onClose={() => setInsert(null)}
          onAdded={(slideId) => {
            setAdded({ id: slideId });
            setInsert(null);
            void refresh();
          }}
          onFailed={() => void refresh()}
        />
      ) : null}
    </>
  );
}
