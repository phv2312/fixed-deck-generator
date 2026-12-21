import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";
import LinearProgress from "@mui/material/LinearProgress";

import { HoldList } from "@/features/publish/components/HoldList";
import { PublicationNotice } from "@/features/publish/components/PublicationNotice";
import { usePublishFlow, type PublishFlow } from "@/features/publish/usePublishFlow";
import { PUBLISH_TEXTS } from "@/features/publish/texts";
import { ApiError, errorText } from "@/shared/api";

interface PublishDialogProps {
  projectId: string;
  slideIds: string[];
  onReviewed: () => void;
  onClose: () => void;
}

function failureText(error: Error): string {
  const own = error instanceof ApiError ? PUBLISH_TEXTS.failed[error.code] : undefined;
  return own ?? errorText(error);
}

function PublishActions({ flow, onReviewed, onClose }: { flow: PublishFlow; onReviewed: () => void; onClose: () => void }): React.JSX.Element {
  const { readiness, open, busy, review, publish } = flow;
  return (
    <DialogActions>
      <Button onClick={onClose}>{PUBLISH_TEXTS.close}</Button>
      {open.some((hold) => hold.code === "no_verdict") ? (
        <Button variant="outlined" disabled={busy} onClick={() => review.mutate(undefined, { onSuccess: onReviewed })}>
          {review.isPending ? PUBLISH_TEXTS.reviewing : PUBLISH_TEXTS.review}
        </Button>
      ) : null}
      <Button variant="contained" disabled={busy || !readiness || open.length > 0}
        onClick={() => readiness && publish.mutate(readiness.revision)}>
        {publish.isPending ? PUBLISH_TEXTS.publishing : PUBLISH_TEXTS.publish}
      </Button>
    </DialogActions>
  );
}

export function PublishDialog({ projectId, slideIds, onReviewed, onClose }: PublishDialogProps): React.JSX.Element {
  const flow = usePublishFlow(projectId);
  const { readiness, open, busy, error } = flow;
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle>{PUBLISH_TEXTS.title}</DialogTitle>
      <DialogContent className="flex flex-col gap-3">
        {busy ? <LinearProgress aria-label={PUBLISH_TEXTS.checking} /> : null}
        {error ? <Alert severity="error">{failureText(error)}</Alert> : null}
        <PublicationNotice projectId={projectId} revision={readiness?.revision} />
        {readiness ? (
          <>
            <DialogContentText>{open.length > 0 ? PUBLISH_TEXTS.held : PUBLISH_TEXTS.ready}</DialogContentText>
            <HoldList holds={readiness.holds} slideIds={slideIds} disabled={busy} onOverride={(id) => flow.override.mutate(id)} />
          </>
        ) : null}
      </DialogContent>
      <PublishActions flow={flow} onReviewed={onReviewed} onClose={onClose} />
    </Dialog>
  );
}
