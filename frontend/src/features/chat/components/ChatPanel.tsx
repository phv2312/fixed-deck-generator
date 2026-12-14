import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";

import { Composer } from "@/features/chat/components/Composer";
import { MessageList } from "@/features/chat/components/MessageList";
import { CHAT_TEXTS } from "@/features/chat/texts";
import type { ChatTurn } from "@/features/chat/useChatTurn";

interface ChatPanelProps {
  projectId: string;
  turn: ChatTurn;
  /** True when the project cannot be opened. The panel then shows a notice instead of history and composer. */
  unavailable: boolean;
  /** Shown beside the message field, for example the token usage of the project. */
  meter?: React.ReactNode;
  /** A text that explains why sending stops. The field then takes no message. */
  blockedText?: string | null;
}

/** The chat of one project: messages, the running turn and the composer. */
export function ChatPanel({ projectId, turn, unavailable, meter, blockedText = null }: ChatPanelProps): React.JSX.Element {
  return (
    <Box
      component="section"
      aria-label={CHAT_TEXTS.panelLabel}
      sx={{ position: "relative", display: "flex", flexDirection: "column", height: "100%", minHeight: 0 }}
    >
      {unavailable ? (
        <Typography variant="body2" color="text.secondary" sx={{ p: 3 }}>
          {CHAT_TEXTS.unavailable}
        </Typography>
      ) : (
        <>
          <MessageList projectId={projectId} turn={turn} />
          <Composer
            projectId={projectId}
            busy={turn.busy || blockedText !== null}
            notice={blockedText}
            meter={meter}
            onSend={(message) => void turn.send(message)}
          />
        </>
      )}
    </Box>
  );
}
