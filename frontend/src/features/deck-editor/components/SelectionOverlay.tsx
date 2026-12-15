import Box from "@mui/material/Box";

import type { Rect } from "@/features/deck-editor/types";

interface SelectionOverlayProps {
  /** The box of the selection, in slide units. */
  box: Rect;
  /** The size of the stage over the size of the slide. */
  scale: number;
  /** A hover shows a thin dashed frame. The selection shows a solid one. */
  hover?: boolean;
}

/** The frame around the selected or the hovered block. It ignores the mouse, so a click goes to the slide. */
export function SelectionOverlay({ box, scale, hover = false }: SelectionOverlayProps): React.JSX.Element {
  return (
    <Box
      aria-hidden
      sx={(theme) => ({
        position: "absolute",
        pointerEvents: "none",
        left: box.x * scale,
        top: box.y * scale,
        width: box.width * scale,
        height: box.height * scale,
        outline: `${theme.spacing(hover ? 0.125 : 0.25)} ${hover ? "dashed" : "solid"} ${theme.palette.primary.main}`,
        outlineOffset: theme.spacing(0.25),
        borderRadius: 0.5,
      })}
    />
  );
}
