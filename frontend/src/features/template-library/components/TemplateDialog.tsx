import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import { useTheme } from "@mui/material/styles";
import Typography from "@mui/material/Typography";
import useMediaQuery from "@mui/material/useMediaQuery";
import { useRef, useState } from "react";

import { TemplateBrowser } from "@/features/template-library/components/TemplateBrowser";
import { useAddSlide, useTemplates } from "@/features/template-library/queries";
import { addErrorText, LIBRARY_TEXTS } from "@/features/template-library/texts";
import type { SlideTemplate } from "@/features/template-library/types";
import type { DeckTheme } from "@/shared/api";
import { SHARED_TEXTS } from "@/shared/texts";
import { ErrorState, LoadingState } from "@/shared/ui";

interface InsertTarget {
  afterId: string | null;
  revision: number;
  theme: DeckTheme;
  width: number;
  height: number;
}

interface TemplateDialogProps {
  projectId: string;
  target: InsertTarget;
  onClose: () => void;
  /** Called with the id of the new slide. */
  onAdded: (slideId: string) => void;
  /** Called when the add fails, because the deck may have changed. */
  onFailed: () => void;
}

function Details({ template }: { template: SlideTemplate | undefined }): React.JSX.Element {
  if (!template) return <Typography color="text.secondary">{LIBRARY_TEXTS.pick}</Typography>;
  return (
    <>
      <Typography variant="h3" component="h3">{template.title}</Typography>
      <Typography>{template.description}</Typography>
      <Typography variant="body2" color="text.secondary" sx={{ display: { xs: "none", sm: "block" } }}>{LIBRARY_TEXTS.placeholder}</Typography>
    </>
  );
}

/** Pick a template and add it to the deck. Mount it only while it is open. */
export function TemplateDialog({ projectId, target, onClose, onAdded, onFailed }: TemplateDialogProps): React.JSX.Element {
  const query = useTemplates();
  const add = useAddSlide(projectId);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const theme = useTheme();
  const phone = useMediaQuery(theme.breakpoints.down("sm"));
  const selected = query.data?.items.find((t) => t.id === selectedId);
  const close = (): void => {
    if (!add.isPending) onClose();
  };
  const confirm = (): void => {
    if (!selected) return;
    add.mutate(
      { templateId: selected.id, afterId: target.afterId, baseRevision: target.revision },
      { onSuccess: (result) => onAdded(result.slide_id), onError: onFailed },
    );
  };
  return (
    <Dialog open onClose={close} fullWidth maxWidth="lg" fullScreen={phone}
      slotProps={{ transition: { onEntered: () => searchRef.current?.focus() } }}>
      <DialogTitle>{LIBRARY_TEXTS.title}</DialogTitle>
      <DialogContent className="flex flex-col gap-4 lg:h-[70vh] lg:flex-row" sx={{ pb: { xs: 0, lg: 2.5 }, "&&": { pt: 1 } }}>
        {query.isPending ? <LoadingState /> : null}
        {query.isError ? <ErrorState error={query.error} onRetry={() => void query.refetch()} /> : null}
        {query.data ? (
          <>
            <TemplateBrowser templates={query.data.items} theme={target.theme} size={target} selectedId={selectedId} onSelect={setSelectedId} searchRef={searchRef} />
            {/* Below the large width it stays at the bottom edge while the cards scroll. */}
            <Box className="sticky bottom-0 flex shrink-0 flex-col gap-2 py-2 lg:static lg:w-64 lg:py-0" sx={{ bgcolor: "background.paper" }}>
              <Details template={selected} />
              {add.isError ? <Alert severity="error">{addErrorText(add.error)}</Alert> : null}
            </Box>
          </>
        ) : null}
      </DialogContent>
      <DialogActions>
        <Button onClick={close} disabled={add.isPending}>{SHARED_TEXTS.cancel}</Button>
        <Button variant="contained" onClick={confirm} disabled={!selected || add.isPending}>
          {add.isPending ? LIBRARY_TEXTS.adding : LIBRARY_TEXTS.add}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
