import CheckCircleOutline from "@mui/icons-material/CheckCircleOutlineOutlined";
import ErrorOutline from "@mui/icons-material/ErrorOutlineOutlined";
import Box from "@mui/material/Box";
import CircularProgress from "@mui/material/CircularProgress";
import Typography from "@mui/material/Typography";
import { visuallyHidden } from "@mui/utils";

import { CHAT_TEXTS } from "@/features/chat/texts";
import type { ToolStatus } from "@/features/chat/types";

const ICON_SIZE = "1rem";

function StatusIcon({ status }: { status: ToolStatus }): React.JSX.Element {
  if (status === "running") return <CircularProgress aria-hidden size={ICON_SIZE} thickness={5} color="inherit" />;
  if (status === "done") return <CheckCircleOutline aria-hidden sx={{ fontSize: ICON_SIZE }} />;
  return <ErrorOutline aria-hidden sx={{ fontSize: ICON_SIZE }} />;
}

const COLORS: Record<ToolStatus, string> = { running: "primary.main", done: "success.main", error: "error.main" };

/**
 * The status of a tool call. A running call spins. Each status has its own shape, and its word is
 * always there for a screen reader. A failed call also shows the word, so it never depends on color.
 */
export function ToolStatusMark({ status }: { status: ToolStatus }): React.JSX.Element {
  const word = CHAT_TEXTS.tools.status[status];
  return (
    <Box component="span" sx={{ display: "flex", flex: "none", alignItems: "center", gap: 0.5, color: COLORS[status] }}>
      <StatusIcon status={status} />
      <Typography variant="caption" sx={status === "error" ? { fontWeight: 600 } : visuallyHidden}>
        {word}
      </Typography>
    </Box>
  );
}
