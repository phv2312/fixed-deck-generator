import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import TextField from "@mui/material/TextField";
import { useState } from "react";

import { useUpdateBudget } from "@/features/usage/queries";
import { USAGE_TEXTS } from "@/features/usage/texts";
import { errorText } from "@/shared/api";

interface BudgetFormProps {
  projectId: string;
  budget: number;
}

const WHOLE_NUMBER = /^\d+$/;
const MAX_BUDGET = 1_000_000_000; // the most that the API takes

/** Change the token budget of the project. */
export function BudgetForm({ projectId, budget }: BudgetFormProps): React.JSX.Element {
  const [text, setText] = useState(String(budget));
  const save = useUpdateBudget(projectId);
  const value = WHOLE_NUMBER.test(text.trim()) ? Number(text.trim()) : 0;
  const invalid = value <= 0 || value > MAX_BUDGET;
  const changed = value !== budget;

  return (
    <form
      className="flex flex-col gap-2"
      onSubmit={(event) => {
        event.preventDefault();
        if (!invalid && changed) save.mutate(value);
      }}
    >
      {save.isError ? <Alert severity="error">{errorText(save.error)}</Alert> : null}
      <TextField
        label={USAGE_TEXTS.budget.label}
        value={text}
        onChange={(event) => setText(event.target.value)}
        error={invalid}
        helperText={invalid ? USAGE_TEXTS.budget.invalid : undefined}
        slotProps={{ htmlInput: { inputMode: "numeric" } }}
        size="small"
        fullWidth
      />
      <Button type="submit" variant="outlined" disabled={invalid || !changed || save.isPending} sx={{ alignSelf: "flex-end" }}>
        {save.isPending ? USAGE_TEXTS.budget.saving : USAGE_TEXTS.budget.save}
      </Button>
    </form>
  );
}
