import LinearProgress from "@mui/material/LinearProgress";
import Typography from "@mui/material/Typography";

import { BuildWorkspace, type BuildSlides } from "@/features/deck-editor";
import { BuildChecklist } from "@/features/interview";
import type { Phase } from "@/features/projects";
import { CancelRunButton, RunNotice, runProgress } from "@/features/runs";
import { BuiltDeck } from "@/pages/project/BuiltDeck";
import { useDeckRun } from "@/pages/project/useDeckRun";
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
  const { run, refresh } = useDeckRun(projectId, phase);
  const notice = <RunNotice projectId={projectId} run={run} locked={locked} onRetried={refresh} />;
  if (phase === "generated") {
    return (
      <div className="flex h-full min-h-0 flex-col gap-2">
        {notice}
        <div className="min-h-0 flex-1"><BuiltDeck projectId={projectId} locked={locked} chatToggle={chatToggle} /></div>
      </div>
    );
  }
  if (phase === "approved") {
    return (
      <div className="mx-auto flex max-w-xl flex-col gap-2 py-12 text-center">
        <Typography variant="h2">{texts.approved.title}</Typography>
        <Typography color="text.secondary">{texts.approved.hint}</Typography>
        {notice}
      </div>
    );
  }
  const running = run?.status === "running";
  return (
    <Building
      projectId={projectId}
      progress={running ? runProgress(run) : progress}
      chatToggle={running ? <>{chatToggle}<CancelRunButton projectId={projectId} onDone={refresh} /></> : chatToggle}
    />
  );
}
