import Button from "@mui/material/Button";
import { useState } from "react";

import { MemoryDialog } from "@/features/memory/components/MemoryDialog";
import { MEMORY_TEXTS } from "@/features/memory/texts";

/** Open the dialog that edits the directives and the knowledge of a project. */
export function MemoryButton({ projectId }: { projectId: string }): React.JSX.Element {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button size="small" onClick={() => setOpen(true)}>{MEMORY_TEXTS.open}</Button>
      {open ? <MemoryDialog projectId={projectId} onClose={() => setOpen(false)} /> : null}
    </>
  );
}
