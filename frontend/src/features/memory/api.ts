import type { Memory } from "@/features/memory/types";
import { apiRequest } from "@/shared/api";

const base = (projectId: string): string => `/api/v1/projects/${projectId}`;

export function getMemory(projectId: string, signal?: AbortSignal): Promise<Memory> {
  return apiRequest<Memory>(`${base(projectId)}/memory`, { signal });
}

export function setDirectives(projectId: string, directives: string[]): Promise<Memory> {
  return apiRequest<Memory>(`${base(projectId)}/directives`, { method: "PUT", body: { directives } });
}
