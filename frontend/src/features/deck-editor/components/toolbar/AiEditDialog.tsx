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

const D = EDITOR_TEXTS.dialog;
const A = EDITOR_TEXTS.ai;

interface AiEditDialogProps {
  open: boolean;
  /** The type of the element, such as "table". */
  type: string;
  busy: boolean;
  error: string | null;
  onClose: () => void;
  onSubmit: (instruction: string) => void;
}

function AiEditForm({ busy, error, onClose, onSubmit }: Omit<AiEditDialogProps, "open" | "type">): React.JSX.Element {
  const [text, setText] = useState("");
  const ready = text.trim() !== "" && !busy;
  return (
    <>
      <DialogContent>
        <TextField label={A.field} helperText={A.hint} fullWidth multiline minRows={3} value={text} disabled={busy}
          onChange={(event) => setText(event.target.value)} sx={{ mt: 1 }} />
        {busy && (
          <div className="flex items-center gap-2 pt-3" role="status">
            <CircularProgress size={18} />
            <span>{A.working}</span>
          </div>
        )}
        {error && <Alert severity="warning" sx={{ mt: 2 }}>{error}</Alert>}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>{D.cancel}</Button>
        <Button variant="contained" disabled={!ready} onClick={() => onSubmit(text.trim())}>{A.submit}</Button>
      </DialogActions>
    </>
  );
}

/** Ask for one instruction. The dialog stays open while the AI works, so no other edit starts. */
export function AiEditDialog({ open, type, ...rest }: AiEditDialogProps): React.JSX.Element {
  return (
    <Dialog open={open} onClose={rest.busy ? undefined : rest.onClose} maxWidth="sm" fullWidth>
      <DialogTitle>{A.title(EDITOR_TEXTS.ai.types[type] ?? type)}</DialogTitle>
      {open && <AiEditForm {...rest} />}
    </Dialog>
  );
}
