import type { Program } from "@/features/programs/types";
import { apiRequest } from "@/shared/api";

const programPath = (projectId: string): string => `/api/v1/projects/${projectId}/program`;

export function getProgram(projectId: string, signal?: AbortSignal): Promise<Program | null> {
  return apiRequest<Program | null>(programPath(projectId), { signal });
}

export function startProgram(projectId: string, goal: string): Promise<Program> {
  return apiRequest<Program>(programPath(projectId), { method: "POST", body: { goal } });
}

export function cancelProgram(projectId: string): Promise<Program | null> {
  return apiRequest<Program | null>(`${programPath(projectId)}/cancel`, { method: "POST" });
}
