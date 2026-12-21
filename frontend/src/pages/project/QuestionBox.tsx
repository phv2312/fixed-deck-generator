import Alert from "@mui/material/Alert";
import Paper from "@mui/material/Paper";

import { QuestionPrompt } from "@/features/interview";
import { RUN_TEXTS, useAnswerQuestion, useQuestions } from "@/features/runs";

interface QuestionBoxProps {
  projectId: string;
  /** True while the assistant works: an answer would be refused. */
  locked: boolean;
  poll: boolean;
  onAnswered: () => void;
}

/** The oldest question that the deck agent or a writer has for the user. */
export function QuestionBox({ projectId, locked, poll, onAnswered }: QuestionBoxProps): React.JSX.Element | null {
  const { data } = useQuestions(projectId, poll);
  const answer = useAnswerQuestion(projectId, onAnswered);
  const question = data?.[0];
  if (!question) return null;
  return (
    <Paper variant="outlined" sx={{ p: 2, maxHeight: "50%", overflow: "auto", flexShrink: 0 }}>
      {answer.isError ? <Alert severity="error">{RUN_TEXTS.answerFailed}</Alert> : null}
      <QuestionPrompt
        key={question.id}
        question={{ question: question.text, options: question.options, allow_multiple: false, free_text: true }}
        disabled={locked || answer.isPending}
        onAnswer={(text) => answer.mutate({ id: question.id, answer: text })}
      />
    </Paper>
  );
}
