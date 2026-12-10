import ListItemButton from "@mui/material/ListItemButton";
import ListItemText from "@mui/material/ListItemText";
import List from "@mui/material/List";
import Paper from "@mui/material/Paper";

import { PictureThumb } from "@/features/chat/components/PictureThumb";
import { CHAT_TEXTS } from "@/features/chat/texts";
import type { MentionMenu } from "@/features/chat/useMentionMenu";

export const MENTION_LIST_ID = "mention-list";
export const mentionOptionId = (id: string): string => `mention-${id}`;

/** The pictures that match what follows the `@`. The focus stays in the message field. */
export function MentionList({ menu }: { menu: MentionMenu }): React.JSX.Element | null {
  if (menu.options.length === 0) return null;
  return (
    <Paper variant="outlined" sx={{ maxHeight: "14rem", overflowY: "auto" }}>
      <List id={MENTION_LIST_ID} role="listbox" aria-label={CHAT_TEXTS.pictures.mentionLabel} dense disablePadding>
        {menu.options.map((upload, index) => (
          <ListItemButton
            key={upload.id}
            id={mentionOptionId(upload.id)}
            role="option"
            aria-selected={index === menu.active}
            selected={index === menu.active}
            tabIndex={-1}
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => menu.pick(upload)}
            sx={{ gap: 1 }}
          >
            <PictureThumb upload={upload} />
            <ListItemText primary={`@${upload.id} · ${upload.name}`} secondary={upload.alt} slotProps={{ secondary: { noWrap: true } }} />
          </ListItemButton>
        ))}
      </List>
    </Paper>
  );
}
