import Button from "@mui/material/Button";
import List from "@mui/material/List";
import ListItem from "@mui/material/ListItem";
import ListItemText from "@mui/material/ListItemText";
import Typography from "@mui/material/Typography";

import { PUBLISH_TEXTS } from "@/features/publish/texts";
import type { Hold } from "@/features/publish/types";

interface HoldListProps {
  holds: Hold[];
  /** The ids of the slides, in the order of the deck. */
  slideIds: string[];
  disabled: boolean;
  onOverride: (holdId: string) => void;
}

/** What stops the publish, with a way to let each soft hold pass. */
export function HoldList({ holds, slideIds, disabled, onOverride }: HoldListProps): React.JSX.Element {
  return (
    <List dense>
      {holds.map((hold) => (
        <ListItem key={hold.id} disableGutters sx={{ gap: 2 }}>
          <ListItemText
            primary={`${hold.slide_id === null ? PUBLISH_TEXTS.deck : PUBLISH_TEXTS.slide(slideIds.indexOf(hold.slide_id) + 1)}: ${PUBLISH_TEXTS.hold[hold.code]}`}
            secondary={hold.detail || null}
          />
          {hold.overridden ? <Typography variant="caption" color="text.secondary">{PUBLISH_TEXTS.overridden}</Typography> : null}
          {!hold.overridden && hold.kind === "soft" ? (
            <Button size="small" color="inherit" disabled={disabled} onClick={() => onOverride(hold.id)}>{PUBLISH_TEXTS.override}</Button>
          ) : null}
        </ListItem>
      ))}
    </List>
  );
}
