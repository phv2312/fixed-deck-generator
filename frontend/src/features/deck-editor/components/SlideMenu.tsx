import MoreHoriz from "@mui/icons-material/MoreHoriz";
import IconButton from "@mui/material/IconButton";
import Menu from "@mui/material/Menu";
import MenuItem from "@mui/material/MenuItem";
import { useState } from "react";

import { DeleteSlideDialog } from "@/features/deck-editor/components/DeleteSlideDialog";
import { EDITOR_TEXTS } from "@/features/deck-editor/texts";

export interface SlideMenuProps {
  projectId: string;
  slideId: string;
  number: number;
  /** True while the deck takes no change. */
  disabled: boolean;
  /** False for the only slide of the deck. */
  canDelete: boolean;
  onAddAfter: () => void;
  onDeleted: () => void;
}

/** The three dots of a thumbnail. A screen with hover shows them on hover and on focus. */
export function SlideMenu({ number, disabled, canDelete, onAddAfter, ...slide }: SlideMenuProps): React.JSX.Element {
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const [confirming, setConfirming] = useState(false);
  const label = EDITOR_TEXTS.slideActions(number);
  const pick = (action: () => void): void => {
    setAnchor(null);
    action();
  };
  return (
    <>
      <IconButton size="small" className="slide-menu" aria-label={label} title={label} aria-haspopup="menu"
        aria-expanded={anchor !== null} disabled={disabled} onClick={(e) => setAnchor(e.currentTarget)}
        sx={{ position: "absolute", top: 4, right: 4, p: 0.25, bgcolor: "background.paper", border: 1, borderColor: "divider",
          "&:hover": { bgcolor: "background.paper" }, "&.Mui-disabled": { visibility: "hidden" } }}>
        <MoreHoriz fontSize="small" />
      </IconButton>
      <Menu anchorEl={anchor} open={anchor !== null} onClose={() => setAnchor(null)}>
        <MenuItem onClick={() => pick(onAddAfter)}>{EDITOR_TEXTS.addAfter}</MenuItem>
        <MenuItem disabled={!canDelete} onClick={() => pick(() => setConfirming(true))}>{EDITOR_TEXTS.deleteSlide}</MenuItem>
      </Menu>
      {confirming ? <DeleteSlideDialog {...slide} number={number} onClose={() => setConfirming(false)} /> : null}
    </>
  );
}
