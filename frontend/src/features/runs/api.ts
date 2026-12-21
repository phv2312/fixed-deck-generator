import type { Run, RunQuestion } from "@/features/runs/types";
import { apiRequest } from "@/shared/api";

const runPath = (projectId: string): string => `/api/v1/projects/${projectId}/run`;

export function getRun(projectId: string, signal?: AbortSignal): Promise<Run | null> {
  return apiRequest<Run | null>(runPath(projectId), { signal });
}

export function cancelRun(projectId: string): Promise<Run | null> {
  return apiRequest<Run | null>(`${runPath(projectId)}/cancel`, { method: "POST" });
}

export function retryRun(projectId: string): Promise<Run | null> {
  return apiRequest<Run | null>(`${runPath(projectId)}/retry`, { method: "POST" });
}

const questionsPath = (projectId: string): string => `/api/v1/projects/${projectId}/questions`;

export function getQuestions(projectId: string, signal?: AbortSignal): Promise<{ questions: RunQuestion[] }> {
  return apiRequest<{ questions: RunQuestion[] }>(questionsPath(projectId), { signal });
}

export function answerQuestion(projectId: string, questionId: string, answer: string): Promise<{ questions: RunQuestion[] }> {
  return apiRequest<{ questions: RunQuestion[] }>(`${questionsPath(projectId)}/${questionId}/answer`, { method: "POST", body: JSON.stringify({ answer }) });
}
