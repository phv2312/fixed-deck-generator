import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import TextField from "@mui/material/TextField";
import { useState } from "react";

import { useMemory, useSetDirectives } from "@/features/memory/queries";
import { MEMORY_TEXTS } from "@/features/memory/texts";
import type { Memory } from "@/features/memory/types";
import { errorText } from "@/shared/api";

function Directives({ projectId, memory }: { projectId: string; memory: Memory }): React.JSX.Element {
  const [text, setText] = useState(memory.directives.join("\n"));
  const save = useSetDirectives(projectId);
  const texts = MEMORY_TEXTS.directives;
  const lines = text.split("\n").map((line) => line.trim()).filter(Boolean);
  return (
    <form className="flex flex-col gap-2" onSubmit={(event) => { event.preventDefault(); save.mutate(lines); }}>
      {save.isError ? <Alert severity="error">{errorText(save.error)}</Alert> : null}
      <TextField label={texts.label} helperText={texts.hint} value={text} onChange={(event) => setText(event.target.value)} multiline minRows={2} size="small" fullWidth />
      <Button type="submit" variant="outlined" disabled={save.isPending} sx={{ alignSelf: "flex-end" }}>{texts.save}</Button>
    </form>
  );
}

export function MemoryDialog({ projectId, onClose }: { projectId: string; onClose: () => void }): React.JSX.Element {
  const memory = useMemory(projectId);
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle>{MEMORY_TEXTS.title}</DialogTitle>
      <DialogContent className="flex flex-col gap-4 pt-2!">
        {memory.isError ? <Alert severity="error">{errorText(memory.error)}</Alert> : null}
        {memory.data ? (
          <Directives projectId={projectId} memory={memory.data} />
        ) : null}
      </DialogContent>
      <DialogActions><Button onClick={onClose}>{MEMORY_TEXTS.close}</Button></DialogActions>
    </Dialog>
  );
}
