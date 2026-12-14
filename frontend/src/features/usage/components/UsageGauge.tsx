import Box from "@mui/material/Box";

import type { TIER_COLOR } from "@/features/usage/tier";

interface UsageGaugeProps {
  /** Share of the budget that is used, from 0 to 100. */
  percent: number;
  color: (typeof TIER_COLOR)[keyof typeof TIER_COLOR];
  /** The gauge is decoration when the text beside it says the same. */
  label?: string;
}

/** A slim bar that fills as the budget is used. It takes the width of its parent. */
export function UsageGauge({ percent, color, label }: UsageGaugeProps): React.JSX.Element {
  const used = Math.min(Math.max(percent, 0), 100);
  return (
    <Box
      role={label ? "progressbar" : undefined}
      aria-label={label}
      aria-valuenow={label ? Math.round(used) : undefined}
      aria-hidden={label ? undefined : true}
      sx={{ height: (t) => t.spacing(0.5), borderRadius: 2, bgcolor: "divider", overflow: "hidden" }}
    >
      <Box sx={{ height: "100%", width: `${used > 0 ? Math.max(used, 4) : 0}%`, bgcolor: `${color}.main`, borderRadius: 2, transition: "width 300ms" }} />
    </Box>
  );
}
