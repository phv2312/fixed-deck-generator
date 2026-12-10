import CheckCircleOutlineOutlined from "@mui/icons-material/CheckCircleOutlineOutlined";
import RadioButtonUncheckedOutlined from "@mui/icons-material/RadioButtonUncheckedOutlined";
import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";
import { visuallyHidden } from "@mui/utils";

import { usePlan } from "@/features/interview/queries";
import { INTERVIEW_TEXTS } from "@/features/interview/texts";
import type { PlanSlide } from "@/features/interview/types";

const T = INTERVIEW_TEXTS.build;

function ChecklistRow({ slide, number, built }: { slide: PlanSlide; number: number; built: boolean }): React.JSX.Element {
  const Icon = built ? CheckCircleOutlineOutlined : RadioButtonUncheckedOutlined;
  return (
    <Box component="li" sx={{ display: "flex", alignItems: "center", gap: 1.5, px: 2, py: 1, borderBottom: 1, borderColor: "divider",
      "&:last-child": { borderBottom: 0 } }}>
      <Icon aria-hidden fontSize="small" sx={{ color: built ? "success.main" : "text.disabled" }} />
      <Typography variant="body2" color="text.secondary" sx={{ minWidth: (t) => t.spacing(3), flex: "none" }}>
        {number}
      </Typography>
      <Typography variant="body2" noWrap sx={{ flex: 1, minWidth: 0, color: built ? "text.primary" : "text.secondary" }}>
        {slide.title}
      </Typography>
      <Typography variant="caption" sx={visuallyHidden}>
        {built ? T.status.built : T.status.waiting}
      </Typography>
    </Box>
  );
}

interface BuildChecklistProps {
  projectId: string;
  /** The ids of the slides that are done. */
  built: readonly string[];
}

/**
 * The planned slides while the deck builds. Each slide gets a check when it is done. The slides build
 * in parallel, so the checks do not come in order.
 */
export function BuildChecklist({ projectId, built }: BuildChecklistProps): React.JSX.Element | null {
  const plan = usePlan(projectId);
  // The progress bar above already says that the build runs, so a missing plan shows nothing.
  if (!plan.data || plan.data.slides.length === 0) return null;
  const done = new Set(built);
  return (
    <Box component="ol" aria-label={T.label}
      sx={{ m: 0, p: 0, listStyle: "none", border: 1, borderColor: "divider", borderRadius: 1, bgcolor: "background.paper" }}>
      {plan.data.slides.map((slide, position) => (
        <ChecklistRow key={slide.id} slide={slide} number={position + 1} built={done.has(slide.id)} />
      ))}
    </Box>
  );
}
