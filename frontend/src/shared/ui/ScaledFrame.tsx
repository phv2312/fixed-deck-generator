import Box from "@mui/material/Box";
import { useRef } from "react";

import { useElementWidth } from "@/shared/hooks";

interface ScaledFrameProps {
  /** The URL of the page. Give `srcDoc` instead when the page is in memory. */
  src?: string;
  srcDoc?: string;
  title: string;
  /** Size of the page inside the frame, in its own units. The frame scales it to fit the width. */
  width: number;
  height: number;
  /** Load the page only when it comes near the screen. Use it for a long list. */
  lazy?: boolean;
  /** Makes the frame take the mouse and lets the parent read its document. The page runs no script. */
  onLoad?: (frame: HTMLIFrameElement) => void;
}

/** A page of the backend, scaled to the width of its box. It ignores the mouse and the keyboard, unless `onLoad` is set. */
export function ScaledFrame({ src, srcDoc, title, width, height, lazy = false, onLoad }: ScaledFrameProps): React.JSX.Element {
  const ref = useRef<HTMLDivElement>(null);
  const scale = useElementWidth(ref) / width;
  return (
    <Box ref={ref} sx={{ position: "relative", width: "100%", aspectRatio: `${width} / ${height}`, overflow: "hidden" }}>
      <iframe
        title={title}
        src={src}
        srcDoc={srcDoc}
        sandbox={onLoad ? "allow-same-origin" : ""}
        onLoad={onLoad ? (event) => onLoad(event.currentTarget) : undefined}
        loading={lazy ? "lazy" : "eager"}
        tabIndex={-1}
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          border: 0,
          pointerEvents: onLoad ? "auto" : "none",
          width,
          height,
          transform: `scale(${scale})`,
          transformOrigin: "top left",
        }}
      />
    </Box>
  );
}
