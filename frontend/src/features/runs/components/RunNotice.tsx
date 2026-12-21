import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";

import { CancelRunButton } from "@/features/runs/components/CancelRunButton";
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

function HeldAlert({ projectId, run, locked, onRetried }: RunNoticeProps & { run: Run }): React.JSX.Element | null {
  const retry = useRetryRun(projectId, onRetried);
  const codes = run.slides.flatMap((slide) => (slide.hold === null ? [] : [slide.hold]));
  if (codes.length === 0) return null;
  const lines = [RUN_TEXTS.held(codes.length), ...new Set(codes.map((code) => RUN_TEXTS.hold[code])), ...(retry.isError ? [RUN_TEXTS.actionFailed] : [])];
  return (
    <Alert severity="warning" action={
      <Button color="inherit" size="small" disabled={locked || retry.isPending} onClick={() => retry.mutate()}>{RUN_TEXTS.retry}</Button>
    }>
      {lines.join(" ")}
    </Alert>
  );
}

/** What the user must know about a run: writers at work, held or kept slides, a failure or a stop. */
export function RunNotice(props: RunNoticeProps): React.JSX.Element | null {
  const { run } = props;
  if (run?.status === "running") {
    const count = run.slides.filter((slide) => slide.status === "queued" || slide.status === "writing").length;
    return (
      <Alert severity="info" action={<CancelRunButton projectId={props.projectId} onDone={props.onRetried} />}>
        {RUN_TEXTS.writing(count)}
      </Alert>
    );
  }
  if (run?.status === "failed") return <Alert severity="error">{RUN_TEXTS.failed}</Alert>;
  if (run?.status === "cancelled") return <Alert severity="info">{RUN_TEXTS.cancelled}</Alert>;
  if (run?.status !== "done") return null;
  return (
    <>
      <HeldAlert {...props} run={run} />
      {run.kept.length > 0 ? <Alert severity="info">{RUN_TEXTS.kept(run.kept.length)}</Alert> : null}
    </>
  );
}
