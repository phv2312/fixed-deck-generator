import LinearProgress from "@mui/material/LinearProgress";
import Skeleton from "@mui/material/Skeleton";
import Typography from "@mui/material/Typography";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { previewSlidePage } from "@/features/deck-editor/api";
import { EditorShell } from "@/features/deck-editor/components/EditorShell";
import { SlideRail } from "@/features/deck-editor/components/SlideRail";
import { SlideThumb } from "@/features/deck-editor/components/SlideThumb";
import { SLIDE_HEIGHT, SLIDE_WIDTH } from "@/features/deck-editor/constants";
import { EDITOR_TEXTS } from "@/features/deck-editor/texts";
import { ScaledFrame } from "@/shared/ui";

/** The deck while it is written: how many slides it will have, and the HTML of those that are done. */
export interface BuildSlides {
  total: number;
  /** The HTML of each written slide by its position from 1. */
  previews: Readonly<Record<number, string>>;
  /** The position of the slide that was written last. */
  latest: number;
}

interface BuildWorkspaceProps {
  projectId: string;
  slides: BuildSlides;
  leading?: React.ReactNode;
}

/** A slide that the assistant just wrote, as the server renders it. It is not saved yet. */
function Preview({ projectId, html, number }: { projectId: string; html: string; number: number }): React.JSX.Element | null {
  const page = useQuery({
    queryKey: ["deck-editor", projectId, "preview", number, html],
    queryFn: ({ signal }) => previewSlidePage(projectId, html, number, signal),
    staleTime: Infinity,
    gcTime: 0,
  });
  if (page.data === undefined) return null;
  return <ScaledFrame srcDoc={page.data} title={EDITOR_TEXTS.previewTitle(number)} width={SLIDE_WIDTH} height={SLIDE_HEIGHT} />;
}

function Pending(): React.JSX.Element {
  return <Skeleton variant="rectangular" sx={{ width: "100%", height: "auto", aspectRatio: "16 / 9" }} />;
}

/**
 * The workspace of the built deck, filled while the assistant writes the slides: a rail with one cell for
 * each slide, and the open slide big on the stage. It follows the slide that was written last until the
 * reader picks one. Nothing can be edited yet; the deck is saved when every slide is done.
 */
export function BuildWorkspace({ projectId, slides, leading }: BuildWorkspaceProps): React.JSX.Element {
  const [picked, setPicked] = useState<number | null>(null);
  const done = Object.keys(slides.previews).length;
  const open = picked ?? slides.latest;
  const numbers = Array.from({ length: slides.total }, (_, at) => at + 1);
  const preview = (number: number): React.JSX.Element => {
    const html = slides.previews[number];
    return html === undefined ? <Pending /> : <Preview projectId={projectId} html={html} number={number} />;
  };
  return (
    <EditorShell
      leading={leading}
      heading={EDITOR_TEXTS.slideLabel(open)}
      status={
        <div className="flex flex-none items-center gap-2" role="status">
          <LinearProgress variant="determinate" value={(done / slides.total) * 100} aria-label={EDITOR_TEXTS.build.label}
            sx={{ width: (t) => t.spacing(12) }} />
          <Typography variant="caption" color="text.secondary">{EDITOR_TEXTS.build.progress(done, slides.total)}</Typography>
        </div>
      }
      rail={
        <SlideRail>
          {numbers.map((number) => (
            <SlideThumb key={number} number={number} current={number === open} onPick={() => setPicked(number)}>
              {preview(number)}
            </SlideThumb>
          ))}
        </SlideRail>
      }
      stage={
        // The same box as the stage of the editor, so the slide has the same size in both.
        <div className="flex w-full flex-col gap-2 lg:w-[min(100cqw,calc((100cqh_-_3rem)*16/9))]">
          <div role="group" aria-label={EDITOR_TEXTS.stageLabel} className="w-full shadow-sm" style={{ aspectRatio: "16 / 9" }}>{preview(open)}</div>
        </div>
      }
    />
  );
}
