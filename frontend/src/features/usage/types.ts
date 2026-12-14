/** The tokens of one project and its budget. See `UsageResponse` in decks/api/usage/payloads.py. */
export interface Usage {
  budget: number;
  input: number;
  /** A part of `input` that the model read from its cache. */
  cached_input: number;
  output: number;
  total: number;
  remaining: number;
  /** Share of the budget that is used, from 0 to 100. */
  percent: number;
  exceeded: boolean;
}

export type UsageTier = "cheap" | "moderate" | "near" | "limit";
