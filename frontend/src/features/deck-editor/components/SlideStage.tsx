import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";
import { useRef } from "react";

import { SelectionOverlay } from "@/features/deck-editor/components/SelectionOverlay";
import { SlideFrame } from "@/features/deck-editor/components/SlideFrame";
import { SLIDE_HEIGHT, SLIDE_WIDTH } from "@/features/deck-editor/constants";
import type { DeckEditorState } from "@/features/deck-editor/hooks/useDeckEditor";
import { EDITOR_TEXTS } from "@/features/deck-editor/texts";
import { useElementWidth } from "@/shared/hooks";

interface SlideStageProps {
  editor: DeckEditorState;
}

/** The slide as the backend renders it, with the frame of the selection on top. */
export function SlideStage({ editor }: SlideStageProps): React.JSX.Element {
  const ref = useRef<HTMLDivElement>(null);
  const scale = useElementWidth(ref) / SLIDE_WIDTH;
  const { slide, frameSrc, locked, editingText } = editor;
  const idle = !locked && !editingText;
  const box = idle ? editor.dom.rect(editor.path) : null;
  const hoverBox = idle && editor.hoverPath ? editor.dom.rect(editor.hoverPath) : null;
  return (
    // 3rem is the room of the hint under the slide. The slide takes the largest 16:9 size that fits the box.
    <div className="flex w-full flex-col gap-2 lg:w-[min(100cqw,calc((100cqh_-_3rem)*16/9))]">
      <Box ref={ref} role="group" aria-label={EDITOR_TEXTS.stageLabel}
        sx={{ position: "relative", width: "100%", aspectRatio: "16 / 9", bgcolor: "background.paper", boxShadow: 1 }}>
        <Box sx={{ position: "absolute", inset: 0, overflow: "hidden" }}>
          {slide && frameSrc && (
            <SlideFrame src={frameSrc} title={EDITOR_TEXTS.slideLabel(slide.index + 1)} width={SLIDE_WIDTH} height={SLIDE_HEIGHT}
              onDocument={editor.onDocument} onPick={editor.pick} onEdit={editor.startEdit} onHover={editor.hover} onKey={editor.onKey} />
          )}
        </Box>
        {hoverBox && <SelectionOverlay hover box={hoverBox} scale={scale} />}
        {box && <SelectionOverlay box={box} scale={scale} />}
      </Box>
      {!locked && <Typography variant="caption" color="text.secondary">{EDITOR_TEXTS.stageHint}</Typography>}
    </div>
  );
}
