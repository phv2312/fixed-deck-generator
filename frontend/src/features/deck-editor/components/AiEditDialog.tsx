import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import CircularProgress from "@mui/material/CircularProgress";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import TextField from "@mui/material/TextField";
import { useState } from "react";

import { EDITOR_TEXTS } from "@/features/deck-editor/texts";

const A = EDITOR_TEXTS.ai;

interface AiEditDialogProps {
  open: boolean;
  /** What the AI changes: the selected block, or the whole slide when nothing is selected. */
  scope: "selection" | "slide";
  onClose: () => void;
  /** Resolves to null, or to the text of the error. */
  onSubmit: (instruction: string) => Promise<string | null>;
}

interface FormProps extends Omit<AiEditDialogProps, "open" | "onSubmit"> {
  busy: boolean;
  error: string | null;
  onSend: (instruction: string) => void;
}

function AiEditForm({ scope, busy, error, onClose, onSend }: FormProps): React.JSX.Element {
  const [text, setText] = useState("");
  return (
    <>
      <DialogContent>
        <TextField label={A.field} helperText={A.hint[scope]} fullWidth multiline minRows={3} value={text} disabled={busy}
          onChange={(event) => setText(event.target.value)} sx={{ mt: 1 }} />
        {busy && (
          <div className="flex items-center gap-2 pt-3" role="status">
            <CircularProgress size="1rem" />
            <span>{A.working}</span>
          </div>
        )}
        {error && <Alert severity="warning" sx={{ mt: 2 }}>{error}</Alert>}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>{A.cancel}</Button>
        <Button variant="contained" disabled={text.trim() === "" || busy} onClick={() => onSend(text.trim())}>{A.submit}</Button>
      </DialogActions>
    </>
  );
}

/** Ask for one instruction. The dialog stays open while the AI works, so no other edit starts. */
export function AiEditDialog({ open, scope, onClose, onSubmit }: AiEditDialogProps): React.JSX.Element {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const send = (instruction: string): void => {
    setBusy(true);
    setError(null);
    void onSubmit(instruction).then((failure) => {
      setBusy(false);
      setError(failure);
      if (failure === null) onClose();
    });
  };
  return (
    <Dialog open={open} onClose={busy ? undefined : onClose} maxWidth="sm" fullWidth>
      <DialogTitle>{A.title[scope]}</DialogTitle>
      {open && <AiEditForm scope={scope} busy={busy} error={error} onClose={onClose} onSend={send} />}
    </Dialog>
  );
}
