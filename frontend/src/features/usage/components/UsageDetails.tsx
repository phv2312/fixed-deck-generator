import Chip from "@mui/material/Chip";
import Divider from "@mui/material/Divider";
import Typography from "@mui/material/Typography";

import { BudgetForm } from "@/features/usage/components/BudgetForm";
import { UsageGauge } from "@/features/usage/components/UsageGauge";
import { compactTokens, exactTokens, wholePercent } from "@/features/usage/format";
import { TIER_COLOR, usageTier } from "@/features/usage/tier";
import { USAGE_TEXTS } from "@/features/usage/texts";
import type { Usage } from "@/features/usage/types";

interface UsageDetailsProps {
  projectId: string;
  usage: Usage;
}

function cachedShare(usage: Usage): number {
  return usage.input > 0 ? Math.round((usage.cached_input / usage.input) * 100) : 0;
}

function Row({ name, value, note }: { name: string; value: string; note?: string }): React.JSX.Element {
  return (
    <div className="flex items-baseline justify-between gap-4">
      <Typography variant="body2" color="text.secondary">
        {name}
      </Typography>
      <Typography variant="body2" sx={{ fontVariantNumeric: "tabular-nums" }}>
        {value}
        {note ? (
          <Typography component="span" variant="caption" color="text.secondary">
            {` ${note}`}
          </Typography>
        ) : null}
      </Typography>
    </div>
  );
}

/** The content of the usage popover: what is left first, then where the tokens went, then the budget field. */
export function UsageDetails({ projectId, usage }: UsageDetailsProps): React.JSX.Element {
  const tier = usageTier(usage);
  return (
    <div className="flex w-80 max-w-full flex-col gap-3 p-4">
      <div className="flex items-start justify-between gap-2">
        <div>
          <Typography component="p" variant="h2" sx={{ fontVariantNumeric: "tabular-nums" }}>
            {exactTokens(usage.remaining)}
          </Typography>
          <Typography variant="caption" color="text.secondary">
            {USAGE_TEXTS.usedOfBudget(wholePercent(usage.percent, usage.exceeded), exactTokens(usage.budget))}
          </Typography>
        </div>
        <Chip size="small" color={TIER_COLOR[tier]} variant="outlined" label={USAGE_TEXTS.tier[tier]} />
      </div>
      <UsageGauge percent={usage.percent} color={TIER_COLOR[tier]} label={USAGE_TEXTS.heading} />
      <Typography variant="body2">{USAGE_TEXTS.hint[tier]}</Typography>
      <div className="flex flex-col gap-1">
        <Row name={USAGE_TEXTS.input} value={compactTokens(usage.input)} />
        <Row name={USAGE_TEXTS.output} value={compactTokens(usage.output)} />
        <Row name="Cached" value={compactTokens(usage.cached_input)} note={`${cachedShare(usage)}% of input`} />
      </div>
      <Divider />
      <BudgetForm key={usage.budget} projectId={projectId} budget={usage.budget} />
    </div>
  );
}
