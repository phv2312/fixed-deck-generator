import { CHART_TYPES } from "@/features/deck-editor/types";
import type { ChartType } from "@/features/deck-editor/types";

/** Pure edits of a chart draft. Values stay text while a person types them. */
export interface ChartDraft {
  type: ChartType;
  categories: string[];
  series: { name: string; values: string[] }[];
  unit: string;
}

const isChartType = (value: unknown): value is ChartType => CHART_TYPES.includes(value as ChartType);

const text = (value: unknown): string => (typeof value === "string" ? value : "");

/** Read the draft of a chart element from its spec. A list of values is one unnamed series. */
export function toChartDraft(props: Record<string, unknown>): ChartDraft {
  const spec = (typeof props.spec === "object" && props.spec !== null ? props.spec : {}) as Record<string, unknown>;
  const categories = Array.isArray(spec.categories) ? spec.categories.map(text) : [];
  const raw = spec.series;
  const named: [string, unknown][] = Array.isArray(raw) ? [["", raw]] : Object.entries((raw ?? {}) as Record<string, unknown>);
  const series = named.map(([name, values]) => ({
    name,
    values: Array.isArray(values) ? values.map((v) => String(v)) : [],
  }));
  return { type: isChartType(spec.type) ? spec.type : "column", categories, series, unit: text(spec.unit) };
}

/** Whether every value is a number, and there is a category and a series. */
export function isChartValid(draft: ChartDraft): boolean {
  return draft.categories.length > 0 && draft.series.length > 0
    && draft.series.every((s) => s.values.every((v) => v.trim() !== "" && Number.isFinite(Number(v))));
}

export function setCategory(draft: ChartDraft, index: number, name: string): ChartDraft {
  return { ...draft, categories: draft.categories.map((c, i) => (i === index ? name : c)) };
}

export function setValue(draft: ChartDraft, series: number, category: number, value: string): ChartDraft {
  const next = draft.series.map((s, i) => (i === series ? { ...s, values: s.values.map((v, j) => (j === category ? value : v)) } : s));
  return { ...draft, series: next };
}

export function setSeriesName(draft: ChartDraft, index: number, name: string): ChartDraft {
  return { ...draft, series: draft.series.map((s, i) => (i === index ? { ...s, name } : s)) };
}

export function addCategory(draft: ChartDraft): ChartDraft {
  return {
    ...draft,
    categories: [...draft.categories, ""],
    series: draft.series.map((s) => ({ ...s, values: [...s.values, "0"] })),
  };
}

export function removeCategory(draft: ChartDraft, index: number): ChartDraft {
  if (draft.categories.length <= 1) return draft;
  return {
    ...draft,
    categories: draft.categories.filter((_, i) => i !== index),
    series: draft.series.map((s) => ({ ...s, values: s.values.filter((_, i) => i !== index) })),
  };
}

export function addSeries(draft: ChartDraft): ChartDraft {
  return { ...draft, series: [...draft.series, { name: "", values: draft.categories.map(() => "0") }] };
}

export function removeSeries(draft: ChartDraft, index: number): ChartDraft {
  return draft.series.length <= 1 ? draft : { ...draft, series: draft.series.filter((_, i) => i !== index) };
}

/**
 * The changes that save a draft. The fields that the form does not show (labels, highlight, centre, totals)
 * stay as they were. A series without a name gets one, because the legend needs it.
 */
export function toChartChanges(draft: ChartDraft, props: Record<string, unknown>): Record<string, unknown> {
  const before = (typeof props.spec === "object" && props.spec !== null ? props.spec : {}) as Record<string, unknown>;
  const series: Record<string, number[]> = {};
  draft.series.forEach((s, i) => {
    series[s.name.trim() === "" ? `Series ${(i + 1).toString()}` : s.name] = s.values.map(Number);
  });
  return { spec: { ...before, type: draft.type, categories: draft.categories, series, unit: draft.unit.trim() === "" ? null : draft.unit } };
}
