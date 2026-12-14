import type { Usage } from "@/features/usage/types";
import { apiRequest } from "@/shared/api";

const usagePath = (projectId: string): string => `/api/v1/projects/${projectId}/usage`;

export function getUsage(projectId: string, signal?: AbortSignal): Promise<Usage> {
  return apiRequest<Usage>(usagePath(projectId), { signal });
}

export function updateBudget(projectId: string, budget: number): Promise<Usage> {
  return apiRequest<Usage>(`${usagePath(projectId)}/budget`, { method: "PUT", body: { budget } });
}
