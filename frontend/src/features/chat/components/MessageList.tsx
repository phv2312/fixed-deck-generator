import Alert from "@mui/material/Alert";
import Typography from "@mui/material/Typography";
import { useEffect, useRef } from "react";

import { AssistantMessage, LiveMessage, UserMessage } from "@/features/chat/components/Messages";
import { useChat, useUploads } from "@/features/chat/queries";
import type { ChatMessage, Upload } from "@/features/chat/types";
import { CHAT_TEXTS } from "@/features/chat/texts";
import type { ChatTurn } from "@/features/chat/useChatTurn";
import { ApiError, errorText } from "@/shared/api";
import { ErrorState, LoadingState } from "@/shared/ui";

interface MessageListProps {
  projectId: string;
  turn: ChatTurn;
}

interface HistoryProps {
  messages: ChatMessage[];
  uploads: Upload[];
}

function HistoryMessages({ messages, uploads }: HistoryProps): React.JSX.Element[] {
  return messages.map((message) =>
    message.role === "user" ? (
      <UserMessage key={message.id} text={message.text} uploads={uploads} />
    ) : (
      <AssistantMessage key={message.id} message={message} />
    ),
  );
}

/** The user message that is on its way, until the history has it. */
function pendingText(messages: ChatMessage[], pending: string | null): string | null {
  const last = messages.at(-1);
  return last?.role === "user" && last.text === pending ? null : pending;
}

interface TailProps {
  turn: ChatTurn;
  pending: string | null;
  uploads: Upload[];
}

function TurnTail({ turn, pending, uploads }: TailProps): React.JSX.Element {
  return (
    <>
      {pending ? <UserMessage text={pending} uploads={uploads} /> : null}
      {turn.live ? <LiveMessage live={turn.live} /> : null}
      {turn.errorCode ? <Alert severity="error">{errorText(new ApiError(turn.errorCode, "", 0, null))}</Alert> : null}
    </>
  );
}

/** A new chat says what to write first, so the white space has a use. */
function EmptyChat(): React.JSX.Element {
  return (
    <div className="m-auto flex max-w-64 flex-col gap-1 text-center">
      <Typography variant="h3" component="p">
        {CHAT_TEXTS.empty.title}
      </Typography>
      <Typography variant="body2" color="text.secondary">
        {CHAT_TEXTS.empty.body}
      </Typography>
    </div>
  );
}

/** The state of the history request: loading or failed. */
function HistoryState({ history }: { history: ReturnType<typeof useChat> }): React.JSX.Element {
  return (
    <>
      {history.isPending ? <LoadingState /> : null}
      {history.isError ? <ErrorState error={history.error} onRetry={() => void history.refetch()} /> : null}
    </>
  );
}

/** The messages of the history, then the message that is on its way, then the turn that runs. */
export function MessageList({ projectId, turn }: MessageListProps): React.JSX.Element {
  const history = useChat(projectId);
  const uploads = useUploads(projectId).data ?? [];
  const endRef = useRef<HTMLDivElement>(null);
  const messages = history.data?.messages ?? [];
  const pending = pendingText(messages, turn.pending);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [messages.length, turn.live?.text, turn.live?.tools.length, turn.pending]);

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-4">
      <HistoryState history={history} />
      {history.isSuccess && messages.length === 0 && !pending && !turn.live ? <EmptyChat /> : null}
      <HistoryMessages messages={messages} uploads={uploads} />
      <TurnTail turn={turn} pending={pending} uploads={uploads} />
      <div ref={endRef} />
    </div>
  );
}
