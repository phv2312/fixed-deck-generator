import Button from "@mui/material/Button";
import { useState } from "react";

import { PublishDialog } from "@/features/publish/components/PublishDialog";
import { PUBLISH_TEXTS } from "@/features/publish/texts";

interface PublishButtonProps {
  projectId: string;
  slideIds: string[];
  /** True while the assistant works: the publish would be refused. */
  locked: boolean;
}

export function PublishButton({ projectId, slideIds, locked }: PublishButtonProps): React.JSX.Element {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button variant="contained" size="small" disabled={locked} onClick={() => setOpen(true)}>{PUBLISH_TEXTS.open}</Button>
      {open ? <PublishDialog projectId={projectId} slideIds={slideIds} onClose={() => setOpen(false)} /> : null}
    </>
  );
}
