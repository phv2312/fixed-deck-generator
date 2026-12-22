import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import LinearProgress from "@mui/material/LinearProgress";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useState } from "react";

import { isWorking, useCancelProgram, useProgram, useRefreshProgram, useStartProgram } from "@/features/programs/queries";
import { PROGRAM_TEXTS } from "@/features/programs/texts";
import type { Program } from "@/features/programs/types";

/** Draws the question of a waiting program. It calls `onAnswered` after the answer. */
type Question = (onAnswered: () => void) => React.ReactNode;

interface ProgramProps {
  projectId: string;
  question: Question;
}

function Progress({ program }: { program: Program }): React.JSX.Element {
  return (
    <div className="flex flex-col gap-2">
      <Typography variant="body2">{program.goal}</Typography>
      <Typography variant="body2" color="text.secondary" role="status">
        {PROGRAM_TEXTS.status[program.status]} · {PROGRAM_TEXTS.progress(program.calls, program.bound)}
      </Typography>
      {isWorking(program) ? <LinearProgress aria-label={PROGRAM_TEXTS.status[program.status]} /> : null}
      {program.result !== null ? (
        <TextField label={PROGRAM_TEXTS.result} value={program.result} multiline maxRows={12} fullWidth slotProps={{ input: { readOnly: true } }} />
      ) : null}
    </div>
  );
}

function GoalForm({ projectId }: { projectId: string }): React.JSX.Element {
  const [goal, setGoal] = useState("");
  const start = useStartProgram(projectId);
  return (
    <form className="flex flex-col gap-2" onSubmit={(event) => { event.preventDefault(); start.mutate(goal.trim(), { onSuccess: () => setGoal("") }); }}>
      {start.isError ? <Alert severity="error">{PROGRAM_TEXTS.startFailed}</Alert> : null}
      <TextField label={PROGRAM_TEXTS.goal} value={goal} onChange={(event) => setGoal(event.target.value)} multiline minRows={2} size="small" fullWidth />
      <Button type="submit" variant="outlined" disabled={start.isPending || !goal.trim()} sx={{ alignSelf: "flex-end" }}>{PROGRAM_TEXTS.start}</Button>
    </form>
  );
}

function ProgramDialog({ projectId, question, onClose }: ProgramProps & { onClose: () => void }): React.JSX.Element {
  const { data: program } = useProgram(projectId);
  const cancel = useCancelProgram(projectId);
  const refresh = useRefreshProgram(projectId);
  const active = isWorking(program) || program?.status === "waiting";
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle>{PROGRAM_TEXTS.title}</DialogTitle>
      <DialogContent className="flex flex-col gap-4">
        <Typography variant="body2" color="text.secondary">{PROGRAM_TEXTS.hint}</Typography>
        {cancel.isError ? <Alert severity="error">{PROGRAM_TEXTS.cancelFailed}</Alert> : null}
        {program ? <Progress program={program} /> : null}
        {program?.status === "waiting" ? question(refresh) : null}
        {active ? null : <GoalForm projectId={projectId} />}
      </DialogContent>
      <DialogActions>
        {active ? <Button color="inherit" disabled={cancel.isPending} onClick={() => cancel.mutate()}>{PROGRAM_TEXTS.cancel}</Button> : null}
        <Button onClick={onClose}>{PROGRAM_TEXTS.close}</Button>
      </DialogActions>
    </Dialog>
  );
}

/** Open the dialog that runs a program and shows its progress. */
export function ProgramButton(props: ProgramProps): React.JSX.Element {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button size="small" onClick={() => setOpen(true)}>{PROGRAM_TEXTS.open}</Button>
      {open ? <ProgramDialog {...props} onClose={() => setOpen(false)} /> : null}
    </>
  );
}
