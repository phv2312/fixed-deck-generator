import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Typography from "@mui/material/Typography";
import { useState } from "react";

import { ToolFieldView } from "@/features/chat/components/ToolFieldView";
import { ToolStatusMark } from "@/features/chat/components/ToolStatusMark";
import { toolLabel } from "@/features/chat/format";
import { CHAT_TEXTS } from "@/features/chat/texts";
import type { ToolCall, ToolField } from "@/features/chat/types";

interface ToolRowProps {
  call: ToolCall;
  onShowAll: (call: ToolCall, field: ToolField) => void;
}

/**
 * One tool call on one line: its status and its name. The input and the output stay hidden until
 * the user asks for them with "View".
 */
export function ToolRow({ call, onShowAll }: ToolRowProps): React.JSX.Element {
  const [open, setOpen] = useState(call.status === "error");
  const panelId = `tool-${call.id}`;
  const label = toolLabel(call.name);
  return (
    <Box component="li" sx={{ borderBottom: 1, borderColor: "divider", "&:last-child": { borderBottom: 0 } }}>
      <Box className="flex min-w-0 items-center gap-2 px-3" sx={(t) => ({ minHeight: t.spacing(5.5) })}>
        <ToolStatusMark status={call.status} />
        <Typography variant="body2" noWrap sx={{ flex: 1, minWidth: 0, fontWeight: 600 }}>
          {label}
        </Typography>
        {call.fields.length > 0 ? (
          <Button
            size="small"
            variant="text"
            onClick={() => setOpen(!open)}
            aria-expanded={open}
            aria-controls={panelId}
            aria-label={open ? CHAT_TEXTS.tools.hideLabel(label) : CHAT_TEXTS.tools.viewLabel(label)}
            sx={{ flex: "none", minWidth: 0, px: 1 }}
          >
            {open ? CHAT_TEXTS.tools.hide : CHAT_TEXTS.tools.view}
          </Button>
        ) : null}
      </Box>
      {open ? (
        <div id={panelId} className="flex flex-col gap-2 px-3 pb-3">
          {call.fields.map((field) => (
            <ToolFieldView key={field.key} field={field} onShowAll={(f) => onShowAll(call, f)} />
          ))}
        </div>
      ) : null}
    </Box>
  );
}
