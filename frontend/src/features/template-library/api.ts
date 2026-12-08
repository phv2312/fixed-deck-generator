import type { NewSlide, SlideCreated, TemplatePage } from "@/features/template-library/types";
import type { DeckTheme } from "@/shared/api";
import { apiRequest, apiUrl } from "@/shared/api";

/** The largest page of the API. The library is smaller than one page. */
const PAGE_SIZE = 100;

export function listTemplates(signal?: AbortSignal): Promise<TemplatePage> {
  return apiRequest<TemplatePage>("/api/v1/templates", { query: { limit: PAGE_SIZE }, signal });
}

export function templateHtmlUrl(templateId: string, theme: DeckTheme): string {
  return apiUrl(`/api/v1/templates/${encodeURIComponent(templateId)}/html`, { theme });
}

export function addSlide(projectId: string, slide: NewSlide): Promise<SlideCreated> {
  return apiRequest<SlideCreated>(`/api/v1/projects/${projectId}/deck/slides`, {
    method: "POST",
    body: { base_revision: slide.baseRevision, template_id: slide.templateId, after_id: slide.afterId },
  });
}
