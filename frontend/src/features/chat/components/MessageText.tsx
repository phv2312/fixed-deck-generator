import Box from "@mui/material/Box";

import { PictureThumb } from "@/features/chat/components/PictureThumb";
import { splitMentions } from "@/features/chat/mentions";
import type { Upload } from "@/features/chat/types";

/** The text of a user message, with each mention shown beside its picture. */
export function MessageText({ text, uploads }: { text: string; uploads: Upload[] }): React.JSX.Element {
  return (
    <>
      {splitMentions(text, uploads).map((part) =>
        part.upload ? (
          <Box
            key={part.at}
            component="span"
            title={part.upload.alt}
            sx={{ display: "inline-flex", alignItems: "center", gap: 0.5, verticalAlign: "middle", fontWeight: 600 }}
          >
            <PictureThumb upload={part.upload} />
            {part.text}
          </Box>
        ) : (
          part.text
        ),
      )}
    </>
  );
}
