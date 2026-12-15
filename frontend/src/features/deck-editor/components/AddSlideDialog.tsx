import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import FormControlLabel from "@mui/material/FormControlLabel";
import Radio from "@mui/material/Radio";
import RadioGroup from "@mui/material/RadioGroup";
import TextField from "@mui/material/TextField";
import { useState } from "react";

import { useEditDeck } from "@/features/deck-editor/queries";
import { EDITOR_TEXTS } from "@/features/deck-editor/texts";
import type { AddMode } from "@/features/deck-editor/types";
import { errorText } from "@/shared/api";
import { SHARED_TEXTS } from "@/shared/texts";

const T = EDITOR_TEXTS.add;
const MODES = Object.keys(T.modes) as AddMode[];

interface AddSlideDialogProps {
  projectId: string;
  /** Where the new slide goes: its position in the deck. */
  index: number;
  /** False for an empty deck: there is no slide to copy. */
  canDuplicate: boolean;
  onClose: () => void;
  /** The id of the new slide. */
  onAdded: (slideId: string) => void;
}

/** Add a slide: an empty one, a copy of the slide before it, or one that the AI writes from an instruction. */
export function AddSlideDialog({ projectId, index, canDuplicate, onClose, onAdded }: AddSlideDialogProps): React.JSX.Element {
  const { edit, isPending } = useEditDeck(projectId);
  const [mode, setMode] = useState<AddMode>("blank");
  const [instruction, setInstruction] = useState("");
  const [error, setError] = useState<string | null>(null);
  const ready = !isPending && (mode !== "ai" || instruction.trim() !== "");
  const submit = (): void => {
    setError(null);
    edit({ kind: "add", mode, index, instruction: mode === "ai" ? instruction.trim() : undefined })
      .then((deck) => {
        const added = deck.slides[index];
        if (added) onAdded(added.id);
      })
      .catch((failure: unknown) => setError(errorText(failure)));
  };
  return (
    <Dialog open onClose={isPending ? undefined : onClose} fullWidth maxWidth="xs">
      <DialogTitle>{T.title}</DialogTitle>
      <DialogContent>
        <RadioGroup value={mode} onChange={(event) => setMode(event.target.value as AddMode)}>
          {MODES.map((value) => (
            <FormControlLabel key={value} value={value} control={<Radio />} label={T.modes[value]}
              disabled={isPending || (value === "duplicate" && !canDuplicate)} />
          ))}
        </RadioGroup>
        {mode === "ai" && (
          <TextField label={T.instruction} fullWidth multiline minRows={3} value={instruction} disabled={isPending}
            onChange={(event) => setInstruction(event.target.value)} sx={{ mt: 1 }} />
        )}
        {error && <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert>}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={isPending}>{SHARED_TEXTS.cancel}</Button>
        <Button variant="contained" onClick={submit} disabled={!ready}>{isPending ? T.working : T.submit}</Button>
      </DialogActions>
    </Dialog>
  );
}
