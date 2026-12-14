import type { Usage, UsageTier } from "@/features/usage/types";

export const TIER_COLOR = { cheap: "success", moderate: "info", near: "warning", limit: "error" } as const satisfies Record<
  UsageTier,
  "success" | "info" | "warning" | "error"
>;

const MODERATE_FROM = 50;
const NEAR_FROM = 80;

/** How full the budget is, in four steps. The step sets the label and the color. */
export function usageTier({ percent, exceeded }: Pick<Usage, "percent" | "exceeded">): UsageTier {
  if (exceeded) return "limit";
  if (percent >= NEAR_FROM) return "near";
  return percent >= MODERATE_FROM ? "moderate" : "cheap";
}
