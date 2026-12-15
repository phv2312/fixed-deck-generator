import Box from "@mui/material/Box";
import ButtonBase from "@mui/material/ButtonBase";
import Typography from "@mui/material/Typography";

import { slideUrl } from "@/features/deck-editor/api";
import { SLIDE_HEIGHT, SLIDE_WIDTH } from "@/features/deck-editor/constants";
import { useEditDeck } from "@/features/deck-editor/queries";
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
  const label = EDITOR_TEXTS.slideLabel(slide.index + 1);
  return (
    <ButtonBase
      onClick={onPick}
      aria-label={label}
      aria-current={current ? "true" : undefined}
      sx={{ display: "flex", alignItems: "flex-start", gap: 1, p: 0.75, flex: "none", borderRadius: 2,
        width: { xs: "10rem", md: "100%" }, "&:hover > div": { boxShadow: 2 } }}
    >
      {/* The current slide has a bold number and a ring, so it does not depend on color alone. */}
      <Typography variant="body2" component="span"
        sx={{ minWidth: (t) => t.spacing(2), color: current ? "primary.main" : "text.secondary", fontWeight: current ? 700 : 400 }}>
        {slide.index + 1}
      </Typography>
      <Box sx={(t) => ({ flex: 1, overflow: "hidden", borderRadius: 1.5, boxShadow: 1,
        bgcolor: "background.paper", outline: current ? `${t.spacing(0.375)} solid ${t.palette.primary.main}` : "none",
        outlineOffset: t.spacing(0.25) })}>
        <ScaledFrame src={slideUrl(projectId, deck, slide.index)} title={label} width={SLIDE_WIDTH} height={SLIDE_HEIGHT} lazy />
      </Box>
    </ButtonBase>
  );
}

/** The open slide after one slide moved from `from` to `to`. */
function afterMove(current: number, from: number, to: number): number {
  if (current === from) return to;
  if (from < current && current <= to) return current - 1;
  return to <= current && current < from ? current + 1 : current;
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
  const { edit } = useEditDeck(projectId);
  const last = deck.slides.length - 1;
  // Move a slide, then keep the same slide open: the one that moved, or the one that it passed.
  const move = (from: number, to: number): void => {
    void edit({ kind: "move", slide: from, to }).then(() => onPick(afterMove(current, from, to)), () => undefined);
  };
  return (
    <nav aria-label={EDITOR_TEXTS.slides} className="flex min-w-0 flex-col gap-2 md:w-48 md:flex-none md:max-h-[80vh] lg:h-full lg:max-h-none">
      {/* Each slide menu holds "Add slide after", the one way to add a slide. */}
      <div className="flex gap-3 overflow-auto p-1 md:min-h-0 md:flex-col">
        {deck.slides.map((slide) => (
          <Box key={slide.id} className="relative flex-none" sx={MENU_REVEAL}>
            <Thumb projectId={projectId} deck={deck} slide={slide}
              current={slide.index === current} onPick={() => onPick(slide.index)} />
            <SlideMenu projectId={projectId} slideId={slide.id} number={slide.index + 1} disabled={disabled}
              canDelete={deck.slides.length > 1} onAddAfter={() => onAdd(slide.id)}
              onMoveUp={slide.index > 0 ? () => move(slide.index, slide.index - 1) : null}
              onMoveDown={slide.index < last ? () => move(slide.index, slide.index + 1) : null}
              onDeleted={() => pickAfterDelete(slide.index)} />
          </Box>
        ))}
      </div>
    </nav>
  );
}
