import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useState } from "react";

import { useAddKnowledge, useMemory, useRemoveKnowledge, useSetDirectives } from "@/features/memory/queries";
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

function Knowledge({ projectId, memory }: { projectId: string; memory: Memory }): React.JSX.Element {
  const [text, setText] = useState("");
  const [source, setSource] = useState("");
  const add = useAddKnowledge(projectId);
  const remove = useRemoveKnowledge(projectId);
  const texts = MEMORY_TEXTS.knowledge;
  const error = add.error ?? remove.error;
  return (
    <div className="flex flex-col gap-2">
      <Typography variant="h3">{texts.title}</Typography>
      <Typography variant="body2" color="text.secondary">{texts.hint}</Typography>
      {error ? <Alert severity="error">{errorText(error)}</Alert> : null}
      {memory.knowledge.length === 0 ? <Typography variant="body2">{texts.empty}</Typography> : null}
      <ul className="flex flex-col gap-1">
        {memory.knowledge.map((entry) => (
          <li key={entry.id} className="flex items-baseline justify-between gap-2">
            <Typography variant="body2">{entry.text} <Typography component="span" variant="caption" color="text.secondary">({entry.source})</Typography></Typography>
            <Button size="small" aria-label={texts.remove(entry.source)} disabled={remove.isPending} onClick={() => remove.mutate(entry.id)}>×</Button>
          </li>
        ))}
      </ul>
      <form
        className="flex flex-col gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          add.mutate({ text: text.trim(), source: source.trim() }, { onSuccess: () => { setText(""); setSource(""); } });
        }}
      >
        <TextField label={texts.text} value={text} onChange={(event) => setText(event.target.value)} size="small" fullWidth />
        <TextField label={texts.source} value={source} onChange={(event) => setSource(event.target.value)} size="small" fullWidth />
        <Button type="submit" variant="outlined" disabled={add.isPending || !text.trim() || !source.trim()} sx={{ alignSelf: "flex-end" }}>{texts.add}</Button>
      </form>
    </div>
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
          <>
            <Directives projectId={projectId} memory={memory.data} />
            <Knowledge projectId={projectId} memory={memory.data} />
          </>
        ) : null}
      </DialogContent>
      <DialogActions><Button onClick={onClose}>{MEMORY_TEXTS.close}</Button></DialogActions>
    </Dialog>
  );
}
