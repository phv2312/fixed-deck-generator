import MoreVert from "@mui/icons-material/MoreVert";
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
  /** Null when the slide is already first or last. */
  onMoveUp: (() => void) | null;
  onMoveDown: (() => void) | null;
  onAddAfter: () => void;
  onDeleted: () => void;
}

/** The three dots of a thumbnail. A screen with hover shows them on hover and on focus. */
export function SlideMenu({ number, disabled, canDelete, onAddAfter, onMoveUp, onMoveDown, ...slide }: SlideMenuProps): React.JSX.Element {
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
        sx={{ position: "absolute", top: 3, right: 3, p: 0, width: 24, height: 24, minWidth: 0, minHeight: 0, borderRadius: 0.5, color: "common.white", bgcolor: "rgba(20, 20, 20, 0.85)",
          "&:hover": { bgcolor: "rgba(20, 20, 20, 0.85)" }, "&.Mui-disabled": { visibility: "hidden" } }}>
        <MoreVert sx={{ fontSize: 18 }} />
      </IconButton>
      <Menu anchorEl={anchor} open={anchor !== null} onClose={() => setAnchor(null)}>
        <MenuItem onClick={() => pick(onAddAfter)}>{EDITOR_TEXTS.addAfter}</MenuItem>
        <MenuItem disabled={!onMoveUp} onClick={() => onMoveUp && pick(onMoveUp)}>{EDITOR_TEXTS.moveUp}</MenuItem>
        <MenuItem disabled={!onMoveDown} onClick={() => onMoveDown && pick(onMoveDown)}>{EDITOR_TEXTS.moveDown}</MenuItem>
        <MenuItem disabled={!canDelete} onClick={() => pick(() => setConfirming(true))}>{EDITOR_TEXTS.deleteSlide}</MenuItem>
      </Menu>
      {confirming ? <DeleteSlideDialog {...slide} number={number} onClose={() => setConfirming(false)} /> : null}
    </>
  );
}
