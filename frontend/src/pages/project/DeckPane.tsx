import LinearProgress from "@mui/material/LinearProgress";
import Typography from "@mui/material/Typography";

import { BuildWorkspace, type BuildSlides } from "@/features/deck-editor";
import { BuildChecklist } from "@/features/interview";
import type { Phase } from "@/features/projects";
import { CancelRunButton, isBusy, RunNotice, runProgress } from "@/features/runs";
import { BuiltDeck } from "@/pages/project/BuiltDeck";
import { QuestionBox } from "@/pages/project/QuestionBox";
import { useDeckRun } from "@/pages/project/useDeckRun";
import { PAGE_TEXTS } from "@/pages/texts";

interface DeckPaneProps {
  projectId: string;
  phase: Phase;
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
export function DeckPane({ projectId, phase, locked, chatToggle }: DeckPaneProps): React.JSX.Element {
  const texts = PAGE_TEXTS.deck;
  const { run, refresh } = useDeckRun(projectId, phase);
  const busy = locked || (run?.orchestrating ?? false);
  const notice = (
    <>
      <RunNotice projectId={projectId} run={run} locked={busy} onRetried={refresh} />
      <QuestionBox projectId={projectId} locked={busy} poll={isBusy(run)} onAnswered={refresh} />
    </>
  );
  if (phase === "generated") {
    return (
      <div className="flex h-full min-h-0 flex-col gap-2">
        {notice}
        <div className="flex min-h-0 flex-1 flex-col gap-2"><BuiltDeck projectId={projectId} locked={busy} chatToggle={chatToggle} onAsked={refresh} /></div>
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
      progress={running ? runProgress(run) : null}
      chatToggle={running ? <>{chatToggle}<CancelRunButton projectId={projectId} onDone={refresh} /></> : chatToggle}
    />
  );
}
