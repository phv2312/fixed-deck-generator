import Alert from "@mui/material/Alert";

import { CancelRunButton } from "@/features/runs/components/CancelRunButton";
import { isBusy } from "@/features/runs/queries";
import { RUN_TEXTS } from "@/features/runs/texts";
import type { Run } from "@/features/runs/types";

interface RunNoticeProps {
  projectId: string;
  run: Run | undefined;
  onCancelled: () => void;
}

/** Tells that writers are at work, with a way to stop them. */
export function RunNotice({ projectId, run, onCancelled }: RunNoticeProps): React.JSX.Element | null {
  if (!run || !isBusy(run)) return null;
  return (
    <Alert severity="info" action={<CancelRunButton projectId={projectId} onDone={onCancelled} />}>
      {RUN_TEXTS.writing(run.running)}
    </Alert>
  );
}
