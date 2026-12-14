import Box from "@mui/material/Box";
import ButtonBase from "@mui/material/ButtonBase";
import Popover from "@mui/material/Popover";
import Typography from "@mui/material/Typography";
import { useState } from "react";

import { UsageDetails } from "@/features/usage/components/UsageDetails";
import { UsageGauge } from "@/features/usage/components/UsageGauge";
import { compactTokens, wholePercent } from "@/features/usage/format";
import { useUsage } from "@/features/usage/queries";
import { TIER_COLOR, usageTier } from "@/features/usage/tier";
import { USAGE_TEXTS } from "@/features/usage/texts";

interface UsageMeterProps {
  projectId: string;
}

/** What is left of the token budget, with a slim gauge of what is used. A click opens the details. */
export function UsageMeter({ projectId }: UsageMeterProps): React.JSX.Element | null {
  const usage = useUsage(projectId).data;
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  if (usage === undefined) return null;
  const color = TIER_COLOR[usageTier(usage)];
  const warn = color === "warning" || color === "error";

  return (
    <>
      <ButtonBase
        aria-label={USAGE_TEXTS.open(wholePercent(usage.percent, usage.exceeded))}
        aria-haspopup="dialog"
        onClick={(event) => setAnchor(event.currentTarget)}
        sx={{ display: "inline-flex", flexDirection: "column", alignItems: "flex-end", gap: 0.5, px: 1, py: 0.5, borderRadius: 1,
          "&:hover": { bgcolor: "action.hover" } }}
      >
        <Typography variant="caption" sx={{ fontVariantNumeric: "tabular-nums", fontWeight: 600, lineHeight: 1, color: warn ? `${color}.main` : "text.secondary" }}>
          {usage.exceeded ? USAGE_TEXTS.exhausted : USAGE_TEXTS.remaining(compactTokens(usage.remaining))}
        </Typography>
        <Box sx={{ width: (t) => t.spacing(7) }}>
          <UsageGauge percent={usage.percent} color={color} />
        </Box>
      </ButtonBase>
      <Popover
        open={anchor !== null}
        anchorEl={anchor}
        onClose={() => setAnchor(null)}
        anchorOrigin={{ vertical: "top", horizontal: "right" }}
        transformOrigin={{ vertical: "bottom", horizontal: "right" }}
      >
        <UsageDetails projectId={projectId} usage={usage} />
      </Popover>
    </>
  );
}
