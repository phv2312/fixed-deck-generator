import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";

import { useRetryRun } from "@/features/runs/queries";
import { RUN_TEXTS } from "@/features/runs/texts";
import type { Run } from "@/features/runs/types";

interface RunNoticeProps {
  projectId: string;
  run: Run | null | undefined;
  /** True while the assistant works: a retry would be refused. */
  locked: boolean;
  onRetried: () => void;
}

/** What the user must know about a run that ended: slides that are held or kept, or a failure. */
export function RunNotice({ projectId, run, locked, onRetried }: RunNoticeProps): React.JSX.Element | null {
  const retry = useRetryRun(projectId, onRetried);
  if (run?.status === "failed") return <Alert severity="error">{RUN_TEXTS.failed}</Alert>;
  if (run?.status !== "done") return null;
  const codes = run.slides.flatMap((slide) => (slide.hold === null ? [] : [slide.hold]));
  return (
    <>
      {codes.length > 0 ? (
        <Alert severity="warning" action={
          <Button color="inherit" size="small" disabled={locked || retry.isPending} onClick={() => retry.mutate()}>{RUN_TEXTS.retry}</Button>
        }>
          {[RUN_TEXTS.held(codes.length), ...new Set(codes.map((code) => RUN_TEXTS.hold[code])), ...(retry.isError ? [RUN_TEXTS.actionFailed] : [])].join(" ")}
        </Alert>
      ) : null}
      {run.kept.length > 0 ? <Alert severity="info">{RUN_TEXTS.kept(run.kept.length)}</Alert> : null}
    </>
  );
}
