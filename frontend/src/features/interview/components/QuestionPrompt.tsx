import Button from "@mui/material/Button";
import Checkbox from "@mui/material/Checkbox";
import Collapse from "@mui/material/Collapse";
import Paper from "@mui/material/Paper";
import Radio from "@mui/material/Radio";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import useMediaQuery from "@mui/material/useMediaQuery";
import { alpha } from "@mui/material/styles";
import type { SxProps, Theme } from "@mui/material/styles";
import { useState } from "react";

import { INTERVIEW_TEXTS } from "@/features/interview/texts";
import type { Question } from "@/features/interview/types";

const HEADING_ID = "interview-question";
const SELECT_MS = 120;
const ANSWER_SEPARATOR = ", ";
const SELECTED_TINT = 0.08;
const WEIGHT_PICKED = 600;
const WEIGHT_IDLE = 500;

interface QuestionPromptProps {
  question: Question;
  disabled: boolean;
  onAnswer: (answer: string) => void;
}

interface ChoiceRowProps {
  label: string;
  checked: boolean;
  multiple: boolean;
  disabled: boolean;
  last: boolean;
  onToggle: () => void;
}

/** The row is the whole hit area. A native radio or checkbox inside keeps the keyboard and the screen reader right. */
function ChoiceRow({ label, checked, multiple, disabled, last, onToggle }: ChoiceRowProps): React.JSX.Element {
  const Control = multiple ? Checkbox : Radio;
  const sx: SxProps<Theme> = (theme) => ({
    display: "flex",
    alignItems: "center",
    gap: 1,
    py: 1,
    pl: 1,
    pr: 2,
    cursor: disabled ? "default" : "pointer",
    borderBottom: last ? "none" : `1px solid ${theme.palette.divider}`,
    bgcolor: checked ? alpha(theme.palette.primary.main, SELECTED_TINT) : "transparent",
    transition: `background-color ${SELECT_MS}ms`,
    "&:hover": { bgcolor: checked ? alpha(theme.palette.primary.main, SELECTED_TINT) : theme.palette.action.hover },
    "&:has(input:focus-visible)": { outline: `2px solid ${theme.palette.primary.main}`, outlineOffset: -2 },
    "@media (prefers-reduced-motion: reduce)": { transition: "none" },
  });
  return (
    <Typography component="label" variant="body1" sx={sx}>
      <Control checked={checked} disabled={disabled} onChange={onToggle} disableRipple />
      <Typography component="span" variant="body1" sx={{ flex: 1, minWidth: 0, fontWeight: checked ? WEIGHT_PICKED : WEIGHT_IDLE }}>
        {label}
      </Typography>
    </Typography>
  );
}

interface AnswerDraft {
  picked: string[];
  otherOn: boolean;
  text: string;
  otherActive: boolean;
  parts: string[];
  setText: (text: string) => void;
  togglePick: (option: string) => void;
  toggleOther: () => void;
}

/** What the user picked and typed. A single question keeps one pick. A multiple question keeps many. */
function useAnswerDraft(question: Question): AnswerDraft {
  const hasOptions = (question.options ?? []).length > 0;
  const multiple = question.allow_multiple;
  const [picked, setPicked] = useState<string[]>([]);
  const [otherOn, setOtherOn] = useState(false);
  const [text, setText] = useState("");
  const typed = text.trim();
  const otherActive = question.free_text && (!hasOptions || otherOn);
  const parts = [...picked, ...(otherActive && typed !== "" ? [typed] : [])];

  function togglePick(option: string): void {
    if (multiple) {
      setPicked((current) => (current.includes(option) ? current.filter((item) => item !== option) : [...current, option]));
      return;
    }
    setPicked([option]);
    setOtherOn(false);
  }

  function toggleOther(): void {
    if (multiple) {
      setOtherOn((on) => !on);
      return;
    }
    setPicked([]);
    setOtherOn(true);
  }

  return { picked, otherOn, text, otherActive, parts, setText, togglePick, toggleOther };
}

function hintFor(question: Question, disabled: boolean): string {
  if (disabled) return INTERVIEW_TEXTS.question.waiting;
  if (!question.options?.length) return INTERVIEW_TEXTS.question.typeAnswer;
  return question.allow_multiple ? INTERVIEW_TEXTS.question.pickMany : INTERVIEW_TEXTS.question.pickOne;
}

/** One question at a time. Pick an option, or type an answer, then send it to the chat as the next message. */
export function QuestionPrompt({ question, disabled, onAnswer }: QuestionPromptProps): React.JSX.Element {
  const options = question.options ?? [];
  const multiple = question.allow_multiple;
  const draft = useAnswerDraft(question);
  const reduceMotion = useMediaQuery("(prefers-reduced-motion: reduce)");
  const canSend = !disabled && draft.parts.length > 0;

  return (
    <form
      className="mx-auto flex w-full max-w-xl flex-col gap-4 pt-8"
      onSubmit={(event) => {
        event.preventDefault();
        if (canSend) onAnswer(draft.parts.join(ANSWER_SEPARATOR));
      }}
    >
      <Typography id={HEADING_ID} variant="h2" component="h2">
        {question.question}
      </Typography>
      <div role={multiple ? "group" : "radiogroup"} aria-labelledby={HEADING_ID} className="flex flex-col gap-3">
        {options.length > 0 ? (
          <Paper variant="outlined" sx={{ overflow: "hidden" }}>
            {options.map((option, index) => (
              <ChoiceRow
                key={option}
                label={option}
                checked={draft.picked.includes(option)}
                multiple={multiple}
                disabled={disabled}
                last={index === options.length - 1 && !question.free_text}
                onToggle={() => draft.togglePick(option)}
              />
            ))}
            {question.free_text ? (
              <ChoiceRow label={INTERVIEW_TEXTS.question.other} checked={draft.otherOn} multiple={multiple} disabled={disabled} last onToggle={draft.toggleOther} />
            ) : null}
          </Paper>
        ) : null}
        <Collapse in={draft.otherActive} timeout={reduceMotion ? 0 : SELECT_MS * 2} unmountOnExit>
          <TextField
            label={INTERVIEW_TEXTS.question.answer}
            value={draft.text}
            onChange={(event) => draft.setText(event.target.value)}
            multiline
            minRows={2}
            disabled={disabled}
            fullWidth
            sx={{ bgcolor: "background.paper" }}
          />
        </Collapse>
      </div>
      <div className="flex flex-wrap items-center gap-4">
        <Button type="submit" variant="contained" disabled={!canSend}>
          {INTERVIEW_TEXTS.question.send}
        </Button>
        <Typography variant="body2" color="text.secondary">
          {hintFor(question, disabled)}
        </Typography>
      </div>
    </form>
  );
}
