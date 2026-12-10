import Chip from "@mui/material/Chip";

import { PictureThumb } from "@/features/chat/components/PictureThumb";
import { CHAT_TEXTS } from "@/features/chat/texts";
import type { Upload } from "@/features/chat/types";

interface PictureStripProps {
  uploads: Upload[];
  onMention: (upload: Upload) => void;
}

/** The pictures of the deck. A click adds the mention to the message. */
export function PictureStrip({ uploads, onMention }: PictureStripProps): React.JSX.Element | null {
  if (uploads.length === 0) return null;
  return (
    <ul aria-label={CHAT_TEXTS.pictures.listLabel} className="m-0 flex max-h-24 list-none flex-wrap gap-1 overflow-y-auto p-0">
      {uploads.map((upload) => (
        <li key={upload.id}>
          <Chip
            icon={<PictureThumb upload={upload} />}
            label={`@${upload.id}`}
            title={upload.alt}
            aria-label={CHAT_TEXTS.pictures.mention(upload.id, upload.name)}
            variant="outlined"
            onClick={() => onMention(upload)}
          />
        </li>
      ))}
    </ul>
  );
}
