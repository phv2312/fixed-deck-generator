import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";

import { INTERVIEW_TEXTS } from "@/features/interview/texts";

/** The first screen of a new deck: an empty slide, centered, that says what to tell the assistant. */
export function BlankSlide(): React.JSX.Element {
  return (
    <div className="flex min-h-full items-center justify-center">
      <Box
        sx={{
          width: "100%",
          maxWidth: "44rem",
          aspectRatio: "16 / 9",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          textAlign: "center",
          justifyContent: "center",
          gap: 1,
          px: { xs: 3, md: 6 },
          border: 2,
          borderStyle: "dashed",
          borderColor: "divider",
          borderRadius: 2,
          bgcolor: "background.paper",
        }}
      >
        <Typography variant="h2" sx={{ maxWidth: "26ch", textWrap: "balance" }}>
          {INTERVIEW_TEXTS.start.title}
        </Typography>
        <Typography color="text.secondary" sx={{ maxWidth: "46ch", textWrap: "pretty" }}>
          {INTERVIEW_TEXTS.start.hint}
        </Typography>
      </Box>
    </div>
  );
}
