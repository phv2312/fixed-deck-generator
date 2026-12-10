import Box from "@mui/material/Box";

import type { Upload } from "@/features/chat/types";
import { apiUrl } from "@/shared/api";

/** A small square preview. The name beside it says what it is, so it has no text of its own. */
export function PictureThumb({ upload }: { upload: Upload }): React.JSX.Element {
  return (
    <Box
      component="img"
      src={apiUrl(upload.url)}
      alt=""
      sx={{ width: "1.5rem", height: "1.5rem", objectFit: "cover", borderRadius: 1, flexShrink: 0 }}
    />
  );
}
