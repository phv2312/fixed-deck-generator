import ButtonBase from "@mui/material/ButtonBase";
import Typography from "@mui/material/Typography";

import { PictureThumb } from "@/features/chat/components/PictureThumb";
import { CHAT_TEXTS } from "@/features/chat/texts";
import type { Upload } from "@/features/chat/types";

interface PictureStripProps {
  uploads: Upload[];
  onMention: (upload: Upload) => void;
}

/** One picture as a small card: the preview, its name, and the mention that a click adds. */
function PictureCard({ upload, onMention }: { upload: Upload; onMention: (upload: Upload) => void }): React.JSX.Element {
  return (
    <ButtonBase
      onClick={() => onMention(upload)}
      title={upload.alt}
      aria-label={CHAT_TEXTS.pictures.mention(upload.id, upload.name)}
      sx={{ display: "flex", alignItems: "center", gap: 1, p: 0.5, pr: 1.5, maxWidth: "14rem", textAlign: "left",
        border: 1, borderColor: "divider", borderRadius: 1, bgcolor: "background.paper",
        "&:hover": { borderColor: "primary.main" } }}
    >
      <PictureThumb upload={upload} size="medium" />
      <span className="flex min-w-0 flex-col">
        <Typography variant="caption" noWrap sx={{ fontWeight: 600 }}>
          {upload.name}
        </Typography>
        <Typography variant="caption" color="text.secondary" noWrap>
          {`@${upload.id}`}
        </Typography>
      </span>
    </ButtonBase>
  );
}

/** The pictures of the deck. A click adds the mention to the message. */
export function PictureStrip({ uploads, onMention }: PictureStripProps): React.JSX.Element | null {
  if (uploads.length === 0) return null;
  return (
    <ul aria-label={CHAT_TEXTS.pictures.listLabel} className="m-0 flex max-h-32 list-none flex-wrap gap-2 overflow-y-auto p-0">
      {uploads.map((upload) => (
        <li key={upload.id}>
          <PictureCard upload={upload} onMention={onMention} />
        </li>
      ))}
    </ul>
  );
}
