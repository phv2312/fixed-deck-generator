import Add from "@mui/icons-material/Add";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Typography from "@mui/material/Typography";
import { Fragment } from "react";

import { slideUrl } from "@/features/deck-editor/api";
import { InsertPoint } from "@/features/deck-editor/components/InsertPoint";
import { SlideMenu } from "@/features/deck-editor/components/SlideMenu";
import { EDITOR_TEXTS } from "@/features/deck-editor/texts";
import type { Deck, DeckSlide } from "@/features/deck-editor/types";
import { ScaledFrame } from "@/shared/ui";

const MENU_REVEAL = {
  "@media (hover: hover)": {
    "& .slide-menu": { opacity: 0 },
    '&:hover .slide-menu, & .slide-menu:focus-visible, & .slide-menu[aria-expanded="true"]': { opacity: 1 },
  },
} as const;

interface ThumbProps {
  projectId: string;
  deck: Deck;
  slide: DeckSlide;
  current: boolean;
  onPick: () => void;
}

function Thumb({ projectId, deck, slide, current, onPick }: ThumbProps): React.JSX.Element {
  const label = EDITOR_TEXTS.slideLabel(slide.index + 1, slide.title);
  return (
    <Box
      component="button"
      type="button"
      onClick={onPick}
      aria-label={label}
      aria-current={current ? "true" : undefined}
      sx={{ display: "flex", alignItems: "flex-start", gap: 1, p: 0, flex: "none", cursor: "pointer",
        bgcolor: "transparent", border: 0, width: { xs: "10rem", md: "100%" },
        "&:hover > div": { borderColor: "primary.light" } }}
    >
      <Typography variant="caption" color="text.secondary" component="span" sx={{ minWidth: 16 }}>
        {slide.index + 1}
      </Typography>
      <Box sx={{ flex: 1, borderStyle: "solid", borderWidth: current ? 2 : 1, borderColor: current ? "primary.main" : "divider", bgcolor: "background.paper" }}>
        <ScaledFrame src={slideUrl(projectId, deck, slide)} title={label} width={deck.width} height={deck.height} lazy />
      </Box>
    </Box>
  );
}

interface SlideListProps {
  projectId: string;
  deck: Deck;
  current: number;
  onPick: (index: number) => void;
  /** Ask for a new slide after the slide `afterId`, or at the end when it is null. */
  onAdd: (afterId: string | null) => void;
  /** True while no slide can be added or deleted. */
  disabled: boolean;
}

/** The slides in a column, or in a row on a narrow screen. Click one to edit it. */
export function SlideList({ projectId, deck, current, onPick, onAdd, disabled }: SlideListProps): React.JSX.Element {
  // Keep the same slide selected, or take its neighbor. A new pick also drops the element selection.
  const pickAfterDelete = (index: number): void => {
    if (index < current) onPick(current - 1);
    if (index === current) onPick(Math.min(current, deck.slides.length - 2));
  };
  return (
    <nav aria-label={EDITOR_TEXTS.slides} className="flex min-w-0 flex-col gap-2 md:w-48 md:flex-none md:max-h-[80vh]">
      <div className="flex gap-2 overflow-auto md:min-h-0 md:flex-col md:pr-1">
        {deck.slides.map((slide) => (
          <Fragment key={slide.id}>
            <Box className="relative flex-none" sx={MENU_REVEAL}>
              <Thumb projectId={projectId} deck={deck} slide={slide}
                current={slide.index === current} onPick={() => onPick(slide.index)} />
              <SlideMenu projectId={projectId} slideId={slide.id} number={slide.index + 1} disabled={disabled}
                canDelete={deck.slides.length > 1} onAddAfter={() => onAdd(slide.id)}
                onDeleted={() => pickAfterDelete(slide.index)} />
            </Box>
            {slide.index < deck.slides.length - 1 ? (
              <InsertPoint label={EDITOR_TEXTS.addSlideAfter(slide.index + 1)} disabled={disabled}
                onClick={() => onAdd(slide.id)} />
            ) : null}
          </Fragment>
        ))}
      </div>
      {/* Outside the scroll area, so a long deck or a narrow screen never hides it. */}
      <Button
        variant="text"
        size="small"
        color="inherit"
        startIcon={<Add fontSize="small" />}
        disabled={disabled}
        onClick={() => onAdd(null)}
        sx={{ flex: "none", alignSelf: "flex-start", color: "text.secondary", fontWeight: 400,
          "&:hover": { color: "primary.main", bgcolor: "transparent" } }}
      >
        {EDITOR_TEXTS.addSlide}
      </Button>
    </nav>
  );
}
