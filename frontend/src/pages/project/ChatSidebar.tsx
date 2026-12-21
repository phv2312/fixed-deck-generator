import Box from "@mui/material/Box";

import { ChatPanel, type ChatTurn } from "@/features/chat";
import { RUN_TEXTS, useRun } from "@/features/runs";
import { USAGE_TEXTS, UsageMeter, useUsage } from "@/features/usage";

interface ChatSidebarProps {
  projectId: string;
  turn: ChatTurn;
  unavailable: boolean;
  /** False folds the column away on a wide screen. A narrow screen always shows the chat. */
  open: boolean;
}

/** The chat as a side column on a wide screen, and below the workspace on a narrow screen. */
export function ChatSidebar({ projectId, turn, unavailable, open }: ChatSidebarProps): React.JSX.Element {
  const exhausted = useUsage(projectId).data?.exceeded ?? false;
  const orchestrating = useRun(projectId, false).data?.orchestrating ?? false;
  const waiting = orchestrating ? RUN_TEXTS.orchestrating : null;
  return (
    <Box
      component="aside"
      className="lg:col-start-1 lg:row-start-1"
      sx={{
        display: open ? "block" : { xs: "block", lg: "none" },
        height: { xs: "32rem", lg: "auto" },
        minHeight: 0,
        overflow: "hidden",
        borderColor: "divider",
        borderStyle: "solid",
        borderWidth: 0,
        borderTopWidth: { xs: 1, lg: 0 },
        borderRightWidth: { xs: 0, lg: 1 },
      }}
    >
      <ChatPanel
        projectId={projectId}
        turn={turn}
        unavailable={unavailable}
        meter={<UsageMeter projectId={projectId} />}
        blockedText={exhausted ? USAGE_TEXTS.blocked : waiting}
      />
    </Box>
  );
}
