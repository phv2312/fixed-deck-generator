import Box from "@mui/material/Box";

import type { Upload } from "@/features/chat/types";
import { apiUrl } from "@/shared/api";

const SIZES = { small: "1.5rem", medium: "2.5rem" } as const;

interface PictureThumbProps {
  upload: Upload;
  size?: keyof typeof SIZES;
}

/**
 * A small square preview. The whole picture fits inside, so a wide logo stays readable. The name
 * beside it says what it is, so it has no text of its own.
 */
export function PictureThumb({ upload, size = "small" }: PictureThumbProps): React.JSX.Element {
  return (
    <Box
      component="img"
      src={apiUrl(upload.url)}
      alt=""
      sx={{ width: SIZES[size], height: SIZES[size], objectFit: "contain", flexShrink: 0, borderRadius: 0.5,
        border: 1, borderColor: "divider", bgcolor: "background.default" }}
    />
  );
}
