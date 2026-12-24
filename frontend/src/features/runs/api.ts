import type { Run } from "@/features/runs/types";
import { apiRequest } from "@/shared/api";

const runPath = (projectId: string): string => `/api/v1/projects/${projectId}/run`;

export function getRun(projectId: string, signal?: AbortSignal): Promise<Run> {
  return apiRequest<Run>(runPath(projectId), { signal });
}

export function cancelRun(projectId: string): Promise<Run> {
  return apiRequest<Run>(`${runPath(projectId)}/cancel`, { method: "POST" });
}
