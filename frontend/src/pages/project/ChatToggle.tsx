import ChatBubbleOutlined from "@mui/icons-material/ChatBubbleOutlined";
import IconButton from "@mui/material/IconButton";

import { PAGE_TEXTS } from "@/pages/texts";
import { CollapsePanelIcon } from "@/shared/ui";

interface ChatToggleProps {
  /** True when the chat column is open. */
  open: boolean;
  onToggle: () => void;
}

/** Opens or folds the chat column. It shows on a wide screen only: a narrow screen always shows the chat. */
export function ChatToggle({ open, onToggle }: ChatToggleProps): React.JSX.Element {
  const label = open ? PAGE_TEXTS.collapseChat : PAGE_TEXTS.openChat;
  return (
    <IconButton size="small" aria-label={label} title={label} onClick={onToggle} sx={{ display: { xs: "none", lg: "inline-flex" } }}>
      {open ? <CollapsePanelIcon /> : <ChatBubbleOutlined />}
    </IconButton>
  );
}
