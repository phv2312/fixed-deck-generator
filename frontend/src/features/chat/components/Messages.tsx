import Box from "@mui/material/Box";
import CircularProgress from "@mui/material/CircularProgress";
import Typography from "@mui/material/Typography";
import Markdown from "react-markdown";

import { MessageText } from "@/features/chat/components/MessageText";
import { ToolGroup } from "@/features/chat/components/ToolGroup";
import { CHAT_TEXTS } from "@/features/chat/texts";
import type { ChatMessage, Upload } from "@/features/chat/types";
import type { LiveTurn } from "@/features/chat/turnReducer";

export function UserMessage({ text, uploads }: { text: string; uploads: Upload[] }): React.JSX.Element {
  return (
    <Box
      sx={{ alignSelf: "flex-end", maxWidth: "85%", px: 2, py: 1, borderRadius: 2, borderBottomRightRadius: (t) => t.spacing(0.5), bgcolor: "primary.main", color: "primary.contrastText", whiteSpace: "pre-wrap" }}
    >
      <Typography variant="body2">
        <MessageText text={text} uploads={uploads} />
      </Typography>
    </Box>
  );
}

function AssistantText({ text }: { text: string }): React.JSX.Element {
  return (
    <Box sx={{ fontSize: "0.9375rem", lineHeight: 1.6, "& p": { m: 0 }, "& p + p": { mt: 1 }, "& ul, & ol": { my: 1, pl: 3 }, wordBreak: "break-word" }}>
      <Markdown>{text}</Markdown>
    </Box>
  );
}

interface AssistantMessageProps {
  message: ChatMessage;
}

/** One assistant turn. A question turn shows the question as its text. */
export function AssistantMessage({ message }: AssistantMessageProps): React.JSX.Element {
  const text = message.text || message.question?.question || "";
  return (
    <div className="flex max-w-full flex-col gap-2">
      {message.tool_calls.length > 0 ? (
        <ToolGroup id={message.id} calls={message.tool_calls} />
      ) : null}
      {text ? <AssistantText text={text} /> : null}
    </div>
  );
}

interface LiveMessageProps {
  live: LiveTurn;
}

/** The turn that runs now: tools so far and the text that streams in. */
export function LiveMessage({ live }: LiveMessageProps): React.JSX.Element {
  return (
    <div className="flex max-w-full flex-col gap-2" aria-live="polite">
      {live.tools.length > 0 ? <ToolGroup id="live" calls={live.tools} live /> : null}
      {live.text ? <AssistantText text={live.text} /> : null}
      {live.text === "" ? (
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
