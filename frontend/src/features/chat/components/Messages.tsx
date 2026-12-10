import Box from "@mui/material/Box";
import CircularProgress from "@mui/material/CircularProgress";
import Typography from "@mui/material/Typography";
import Markdown from "react-markdown";

import { MessageText } from "@/features/chat/components/MessageText";
import { ToolGroup } from "@/features/chat/components/ToolGroup";
import { CHAT_TEXTS } from "@/features/chat/texts";
import type { ChatMessage, ToolCall, ToolField, Upload } from "@/features/chat/types";
import type { LiveTurn } from "@/features/chat/turnReducer";

type ShowAll = (call: ToolCall, field: ToolField) => void;

export function UserMessage({ text, uploads }: { text: string; uploads: Upload[] }): React.JSX.Element {
  return (
    <Box
      sx={{ alignSelf: "flex-end", maxWidth: "85%", px: 2, py: 1.5, borderRadius: 1, bgcolor: "primary.main", color: "primary.contrastText", whiteSpace: "pre-wrap" }}
    >
      <Typography variant="body2">
        <MessageText text={text} uploads={uploads} />
      </Typography>
    </Box>
  );
}

function AssistantText({ text }: { text: string }): React.JSX.Element {
  return (
    <Box sx={{ fontSize: "0.875rem", lineHeight: 1.5, "& p": { m: 0 }, "& p + p": { mt: 1 }, "& ul, & ol": { my: 1, pl: 3 }, wordBreak: "break-word" }}>
      <Markdown>{text}</Markdown>
    </Box>
  );
}

interface AssistantMessageProps {
  message: ChatMessage;
  /** True for the question that waits for an answer. The question panel shows it, so the chat only points there. */
  questionOpen?: boolean;
  onShowAll: ShowAll;
}

/** The text of an assistant turn. An open question only points to the question panel. */
function AssistantBody({ message, questionOpen }: { message: ChatMessage; questionOpen: boolean }): React.JSX.Element | null {
  if (questionOpen && !message.text && message.question) {
    return (
      <Typography variant="body2" color="text.secondary">
        {CHAT_TEXTS.questionOpen}
      </Typography>
    );
  }
  const text = message.text || message.question?.question || "";
  return text ? <AssistantText text={text} /> : null;
}

/** One assistant turn: its tools, then its text. An answered question turn shows the question as its text. */
export function AssistantMessage({ message, questionOpen = false, onShowAll }: AssistantMessageProps): React.JSX.Element {
  return (
    <div className="flex max-w-full flex-col gap-2">
      {message.tool_calls.length > 0 ? (
        <ToolGroup id={message.id} calls={message.tool_calls} onShowAll={onShowAll} />
      ) : null}
      <AssistantBody message={message} questionOpen={questionOpen} />
    </div>
  );
}

interface LiveMessageProps {
  live: LiveTurn;
  onShowAll: ShowAll;
}

/** The turn that runs now: tools so far and the text that streams in. */
export function LiveMessage({ live, onShowAll }: LiveMessageProps): React.JSX.Element {
  return (
    <div className="flex max-w-full flex-col gap-2" aria-live="polite">
      {live.tools.length > 0 ? <ToolGroup id="live" calls={live.tools} live onShowAll={onShowAll} /> : null}
      {live.text ? <AssistantText text={live.text} /> : null}
      {live.text === "" || live.tools.some((tool) => tool.status === "running") ? (
        <div role="status" className="flex items-center gap-2">
          <CircularProgress aria-hidden size="1rem" />
          <Typography variant="caption" color="text.secondary">
            {live.status ?? CHAT_TEXTS.assistantWorking}
          </Typography>
        </div>
      ) : null}
    </div>
  );
}
