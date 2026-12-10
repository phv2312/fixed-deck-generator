import Box from "@mui/material/Box";

import { ChatPanel, type ChatTurn } from "@/features/chat";

interface ChatSidebarProps {
  projectId: string;
  turn: ChatTurn;
  unavailable: boolean;
  /** False folds the column away on a wide screen. A narrow screen always shows the chat. */
  open: boolean;
  /** Each new value puts the focus in the message field. */
  focusRequest: number;
}

/** The chat as a side column on a wide screen, and below the workspace on a narrow screen. */
export function ChatSidebar({ projectId, turn, unavailable, open, focusRequest }: ChatSidebarProps): React.JSX.Element {
  return (
    <Box
      component="aside"
      className="lg:col-start-1 lg:row-start-1"
      sx={{ display: open ? "block" : { xs: "block", lg: "none" }, borderStyle: "solid", borderColor: "divider", borderWidth: 0,
        borderTopWidth: { xs: 1, lg: 0 }, borderRightWidth: { lg: 1 }, height: { xs: "32rem", lg: "auto" }, minHeight: 0, overflow: "hidden" }}
    >
      <ChatPanel projectId={projectId} turn={turn} unavailable={unavailable} focusRequest={focusRequest} />
    </Box>
  );
}
