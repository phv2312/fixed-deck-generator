import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";

interface EditorShellProps {
  /** Shown before the heading, such as the button that folds the chat. */
  leading?: React.ReactNode;
  heading: string;
  /** Shown at the end of the top bar. */
  status: React.ReactNode;
  /** The column of slides. */
  rail: React.ReactNode;
  /** The row of tools above the slide. */
  bar?: React.ReactNode;
  /** The big slide. */
  stage: React.ReactNode;
}

/**
 * The frame of the deck workspace: top bar, slide rail and stage. The built deck and the deck that is
 * being written share it. On a wide screen it is one framed workspace that fills the pane: the rail and
 * the stage scroll on their own, and the page does not. The frame is the only border; the rail is tinted.
 */
export function EditorShell({ leading, heading, status, rail, bar, stage }: EditorShellProps): React.JSX.Element {
  return (
    <Box className="flex flex-col lg:h-full"
      sx={{ border: 1, borderColor: "divider", borderRadius: 2, bgcolor: "background.paper", overflow: "hidden" }}>
      <div className="flex min-w-0 items-center gap-2 px-3 py-2">
        {leading}
        <Typography variant="h3" component="h2" noWrap title={heading} sx={{ minWidth: 0, flex: 1 }}>{heading}</Typography>
        {status}
      </div>
      <div className="flex flex-col gap-4 md:flex-row lg:min-h-0 lg:flex-1">
        <Box sx={{ p: 1, bgcolor: "background.default" }} className="md:flex-none lg:min-h-0">{rail}</Box>
        <div className="flex min-w-0 flex-1 flex-col gap-3 p-3 lg:min-h-0">
          {bar}
          {/* The stage is sized from this box, so the whole slide fits without scrolling. */}
          <div className="flex justify-center lg:min-h-0 lg:flex-1 lg:items-start lg:[container-type:size]">{stage}</div>
        </div>
      </div>
    </Box>
  );
}
