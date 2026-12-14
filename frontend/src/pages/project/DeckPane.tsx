import LinearProgress from "@mui/material/LinearProgress";
import Typography from "@mui/material/Typography";

import { BuildChecklist } from "@/features/interview";
import type { Phase } from "@/features/projects";
import { BuiltDeck } from "@/pages/project/BuiltDeck";
import { PAGE_TEXTS } from "@/pages/texts";

interface DeckPaneProps {
  projectId: string;
  phase: Phase;
  /** The slides that are done while the deck builds, from the running turn. */
  progress: { built: string[]; total: number } | null;
  /** True while the assistant works. The editor takes no edit. */
  locked: boolean;
  onAskAi: () => void;
  chatToggle: React.ReactNode;
}

/** The deck editor once the deck is built; before that, the state of the build. */
export function DeckPane({ projectId, phase, progress, locked, onAskAi, chatToggle }: DeckPaneProps): React.JSX.Element {
  const texts = PAGE_TEXTS.deck;
  if (phase === "generated") return <BuiltDeck projectId={projectId} locked={locked} onAskAi={onAskAi} chatToggle={chatToggle} />;
  if (phase === "approved") {
    return (
      <div className="mx-auto flex max-w-xl flex-col gap-2 py-12 text-center">
        <Typography variant="h2">{texts.approved.title}</Typography>
        <Typography color="text.secondary">{texts.approved.hint}</Typography>
      </div>
    );
  }
  const built = progress?.built ?? [];
  const value = progress && progress.total > 0 ? (built.length / progress.total) * 100 : undefined;
  return (
    <div className="mx-auto flex w-full max-w-xl flex-col gap-4 py-12">
      <Typography variant="h2">{texts.generating.title}</Typography>
      <LinearProgress
        variant={value === undefined ? "indeterminate" : "determinate"}
        value={value}
        aria-label={texts.generating.title}
      />
      <Typography color="text.secondary" role="status">
        {progress ? texts.generating.progress(built.length, progress.total) : texts.working}
      </Typography>
      <BuildChecklist projectId={projectId} built={built} />
    </div>
  );
}
