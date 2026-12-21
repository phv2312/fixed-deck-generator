import Button from "@mui/material/Button";
import { useState } from "react";

import { PublishDialog } from "@/features/publish/components/PublishDialog";
import { PUBLISH_TEXTS } from "@/features/publish/texts";

interface PublishButtonProps {
  projectId: string;
  slideIds: string[];
  /** True while the assistant works: the publish would be refused. */
  locked: boolean;
  /** Called when a review ended: it can leave a question for the user. */
  onReviewed: () => void;
}

export function PublishButton({ projectId, slideIds, locked, onReviewed }: PublishButtonProps): React.JSX.Element {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button variant="contained" size="small" disabled={locked} onClick={() => setOpen(true)}>{PUBLISH_TEXTS.open}</Button>
      {open ? <PublishDialog projectId={projectId} slideIds={slideIds} onReviewed={onReviewed} onClose={() => setOpen(false)} /> : null}
    </>
  );
}
