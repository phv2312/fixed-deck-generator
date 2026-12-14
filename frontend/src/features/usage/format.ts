const SHORT = new Intl.NumberFormat("vi", { maximumFractionDigits: 1 });
const EXACT = new Intl.NumberFormat("vi");
const THOUSAND = 1_000;
const MILLION = 1_000_000;

/** Short form of a token count, for example `128K`. */
export function compactTokens(count: number): string {
  if (count >= MILLION) return `${SHORT.format(count / MILLION)}M`;
  if (count >= THOUSAND) return `${SHORT.format(count / THOUSAND)}K`;
  return EXACT.format(count);
}

/** Full form of a token count, with separators. */
export function exactTokens(count: number): string {
  return EXACT.format(count);
}

/** Whole percent for text. Some use never shows 0, and a budget that is not used up never shows 100. */
export function wholePercent(percent: number, exceeded: boolean): number {
  if (exceeded) return 100;
  return percent > 0 ? Math.min(Math.max(Math.floor(percent), 1), 99) : 0;
}
