import LinearProgress from "@mui/material/LinearProgress";
import Typography from "@mui/material/Typography";

import { BuildWorkspace, type BuildSlides } from "@/features/deck-editor";
import { BuildChecklist } from "@/features/interview";
import type { Phase } from "@/features/projects";
import { BuiltDeck } from "@/pages/project/BuiltDeck";
import { PAGE_TEXTS } from "@/pages/texts";

interface DeckPaneProps {
  projectId: string;
  phase: Phase;
  /** The slides that are done while the deck builds, from the running turn. */
  progress: BuildSlides | null;
  /** True while the assistant works. The editor takes no edit. */
  locked: boolean;
  chatToggle: React.ReactNode;
}

/** Before the total is known: an open bar. After it, the workspace of the deck fills as slides are written. */
function Building({ projectId, progress, chatToggle }: { projectId: string; progress: BuildSlides | null; chatToggle: React.ReactNode }): React.JSX.Element {
  const texts = PAGE_TEXTS.deck;
  if (progress && progress.total > 0) return <BuildWorkspace projectId={projectId} slides={progress} leading={chatToggle} />;
  return (
    <div className="mx-auto flex w-full max-w-xl flex-col gap-4 py-12">
      <Typography variant="h2">{texts.generating.title}</Typography>
      <LinearProgress aria-label={texts.generating.title} />
      <Typography color="text.secondary" role="status">{texts.working}</Typography>
      <BuildChecklist projectId={projectId} built={[]} />
    </div>
  );
}

/** The deck editor once the deck is built; before that, the state of the build. */
export function DeckPane({ projectId, phase, progress, locked, chatToggle }: DeckPaneProps): React.JSX.Element {
  const texts = PAGE_TEXTS.deck;
  if (phase === "generated") return <BuiltDeck projectId={projectId} locked={locked} chatToggle={chatToggle} />;
  if (phase === "approved") {
    return (
      <div className="mx-auto flex max-w-xl flex-col gap-2 py-12 text-center">
        <Typography variant="h2">{texts.approved.title}</Typography>
        <Typography color="text.secondary">{texts.approved.hint}</Typography>
      </div>
    );
  }
  return <Building projectId={projectId} progress={progress} chatToggle={chatToggle} />;
}
