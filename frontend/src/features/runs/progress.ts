import type { Run } from "@/features/runs/types";

/** The slides of a running run, as the build workspace shows them. `latest` is the furthest written slide. */
export function runProgress(run: Run): { total: number; previews: Record<number, string>; latest: number } {
  const previews: Record<number, string> = {};
  let latest = 1;
  run.slides.forEach((slide, at) => {
    if (slide.html === null) return;
    previews[at + 1] = slide.html;
    latest = at + 1;
  });
  return { total: run.slides.length, previews, latest };
}
