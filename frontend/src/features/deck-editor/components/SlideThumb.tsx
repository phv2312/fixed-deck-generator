import Box from "@mui/material/Box";
import ButtonBase from "@mui/material/ButtonBase";
import Typography from "@mui/material/Typography";

import { EDITOR_TEXTS } from "@/features/deck-editor/texts";

interface SlideThumbProps {
  /** The position of the slide, from 1. */
  number: number;
  current: boolean;
  onPick: () => void;
  /** The small picture of the slide. */
  children: React.ReactNode;
}

/** One slide of the rail: its number and a small picture. */
export function SlideThumb({ number, current, onPick, children }: SlideThumbProps): React.JSX.Element {
  return (
    <ButtonBase
      onClick={onPick}
      aria-label={EDITOR_TEXTS.slideLabel(number)}
      aria-current={current ? "true" : undefined}
      sx={{ display: "flex", alignItems: "flex-start", gap: 1, p: 0.75, flex: "none", borderRadius: 2,
        width: { xs: "10rem", md: "100%" }, "&:hover > div": { boxShadow: 2 } }}
    >
      {/* The current slide has a bold number and a ring, so it does not depend on color alone. */}
      <Typography variant="body2" component="span"
        sx={{ minWidth: (t) => t.spacing(2), color: current ? "primary.main" : "text.secondary", fontWeight: current ? 700 : 400 }}>
        {number}
      </Typography>
      <Box sx={(t) => ({ flex: 1, overflow: "hidden", borderRadius: 1.5, boxShadow: 1,
        bgcolor: "background.paper", outline: current ? `${t.spacing(0.375)} solid ${t.palette.primary.main}` : "none",
        outlineOffset: t.spacing(0.25) })}>
        {children}
      </Box>
    </ButtonBase>
  );
}
