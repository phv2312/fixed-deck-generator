import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";

import { ToolStatusMark } from "@/features/chat/components/ToolStatusMark";
import type { ToolCall } from "@/features/chat/types";

interface ToolRowProps {
  call: ToolCall;
}

/** One tool call: its name and status. */
export function ToolRow({ call }: ToolRowProps): React.JSX.Element {
  return (
    <Box
      component="li"
      sx={{ display: "flex", alignItems: "center", gap: 1, px: 1.5, py: 0.5, minHeight: 36, borderBottom: 1, borderColor: "divider", "&:last-child": { borderBottom: 0 } }}
    >
      <Typography variant="caption" noWrap sx={{ flex: 1, minWidth: 0, fontFamily: "ui-monospace, Menlo, monospace", fontWeight: 700 }}>
        {call.name}
      </Typography>
      <ToolStatusMark status={call.status} />
    </Box>
  );
}
