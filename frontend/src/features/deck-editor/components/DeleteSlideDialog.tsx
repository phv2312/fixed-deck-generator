import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";

import { useDeleteSlide } from "@/features/deck-editor/queries";
import { EDITOR_TEXTS } from "@/features/deck-editor/texts";
import { ApiError, errorText } from "@/shared/api";
import { SHARED_TEXTS } from "@/shared/texts";

interface DeleteSlideDialogProps {
  projectId: string;
  slideId: string;
  number: number;
  onClose: () => void;
  onDeleted: () => void;
}

function failureText(error: Error): string {
  const own = error instanceof ApiError ? EDITOR_TEXTS.deleteFailed[error.code] : undefined;
  return own ?? errorText(error);
}

export function DeleteSlideDialog({ projectId, slideId, number, onClose, onDeleted }: DeleteSlideDialogProps): React.JSX.Element {
  const remove = useDeleteSlide(projectId);
  const confirm = (): void => {
    // A promise, not a mutate callback: the thumbnail and this dialog are gone when the delete ends.
    void remove.mutateAsync(slideId).then(onDeleted, () => undefined);
  };
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="xs">
      <DialogTitle>{EDITOR_TEXTS.deleteTitle(number)}</DialogTitle>
      <DialogContent>
        <DialogContentText>{EDITOR_TEXTS.deleteBody}</DialogContentText>
        {remove.isError ? <Alert severity="error">{failureText(remove.error)}</Alert> : null}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{SHARED_TEXTS.cancel}</Button>
        <Button color="error" variant="contained" onClick={confirm} disabled={remove.isPending}>
          {remove.isPending ? EDITOR_TEXTS.deleting : EDITOR_TEXTS.deleteSlide}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
