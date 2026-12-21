import type { Publication, Readiness } from "@/features/publish/types";
import { apiRequest, apiUrl } from "@/shared/api";

const base = (projectId: string): string => `/api/v1/projects/${projectId}`;

export function getHolds(projectId: string, signal?: AbortSignal): Promise<Readiness> {
  return apiRequest<Readiness>(`${base(projectId)}/holds`, { signal });
}

export function overrideHold(projectId: string, holdId: string): Promise<Readiness> {
  return apiRequest<Readiness>(`${base(projectId)}/holds/${holdId}/override`, { method: "POST" });
}

export function reviewDeck(projectId: string): Promise<Readiness> {
  return apiRequest<Readiness>(`${base(projectId)}/review`, { method: "POST" });
}

export function publishDeck(projectId: string, revision: number): Promise<Publication> {
  return apiRequest<Publication>(`${base(projectId)}/publish`, { method: "POST", body: { revision } });
}

export function getPublication(projectId: string, signal?: AbortSignal): Promise<Publication | null> {
  return apiRequest<Publication | null>(`${base(projectId)}/publication`, { signal });
}

/** URL of the published page, to open it or to save it as a file. */
export function publishedPageUrl(projectId: string, download: boolean): string {
  return apiUrl(`${base(projectId)}/publication/html`, download ? { download: "true" } : undefined);
}
