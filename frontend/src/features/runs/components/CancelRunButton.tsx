import Button from "@mui/material/Button";

import { useCancelRun } from "@/features/runs/queries";
import { RUN_TEXTS } from "@/features/runs/texts";

export function CancelRunButton({ projectId, onDone }: { projectId: string; onDone: () => void }): React.JSX.Element {
  const cancel = useCancelRun(projectId, onDone);
  return (
    <Button variant="outlined" color="inherit" size="small" disabled={cancel.isPending} onClick={() => cancel.mutate()}>
      {cancel.isError ? RUN_TEXTS.actionFailed : RUN_TEXTS.cancel}
    </Button>
  );
}
