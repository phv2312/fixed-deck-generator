import Alert from "@mui/material/Alert";
import { useEffect, useRef } from "react";

import { AssistantMessage, LiveMessage, UserMessage } from "@/features/chat/components/Messages";
import { useChat, useUploads } from "@/features/chat/queries";
import { CHAT_TEXTS } from "@/features/chat/texts";
import type { ChatMessage, ToolCall, ToolField, Upload } from "@/features/chat/types";
import type { ChatTurn } from "@/features/chat/useChatTurn";
import { ApiError, errorText } from "@/shared/api";
import { EmptyState, ErrorState, LoadingState } from "@/shared/ui";

type ShowAll = (call: ToolCall, field: ToolField) => void;

interface MessageListProps {
  projectId: string;
  turn: ChatTurn;
  onShowAll: ShowAll;
}

interface HistoryProps {
  messages: ChatMessage[];
  uploads: Upload[];
  onShowAll: ShowAll;
}

function HistoryMessages({ messages, uploads, onShowAll }: HistoryProps): React.JSX.Element[] {
  return messages.map((message) =>
    message.role === "user" ? (
      <UserMessage key={message.id} text={message.text} uploads={uploads} />
    ) : (
      <AssistantMessage key={message.id} message={message} onShowAll={onShowAll} />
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
  onShowAll: ShowAll;
}

function TurnTail({ turn, pending, uploads, onShowAll }: TailProps): React.JSX.Element {
  return (
    <>
      {pending ? <UserMessage text={pending} uploads={uploads} /> : null}
      {turn.live ? <LiveMessage live={turn.live} onShowAll={onShowAll} /> : null}
      {turn.errorCode ? <Alert severity="error">{errorText(new ApiError(turn.errorCode, "", 0, null))}</Alert> : null}
    </>
  );
}

function HistoryState({ history, empty }: { history: ReturnType<typeof useChat>; empty: boolean }): React.JSX.Element {
  return (
    <>
      {history.isPending ? <LoadingState /> : null}
      {history.isError ? <ErrorState error={history.error} onRetry={() => void history.refetch()} /> : null}
      {history.data && empty ? <EmptyState title={CHAT_TEXTS.empty.title} hint={CHAT_TEXTS.empty.hint} /> : null}
    </>
  );
}

/** The messages of the history, then the message that is on its way, then the turn that runs. */
export function MessageList({ projectId, turn, onShowAll }: MessageListProps): React.JSX.Element {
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
      <HistoryState history={history} empty={messages.length === 0 && !pending} />
      <HistoryMessages messages={messages} uploads={uploads} onShowAll={onShowAll} />
      <TurnTail turn={turn} pending={pending} uploads={uploads} onShowAll={onShowAll} />
      <div ref={endRef} />
    </div>
  );
}
