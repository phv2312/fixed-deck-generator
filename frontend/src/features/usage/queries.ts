import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";

import { getUsage, updateBudget } from "@/features/usage/api";
import type { Usage } from "@/features/usage/types";

export const usageKeys = {
  all: ["usage"] as const,
  detail: (projectId: string) => ["usage", projectId] as const,
};

/** The tokens of a project and its budget. */
export function useUsage(projectId: string): ReturnType<typeof useQuery<Usage>> {
  return useQuery({
    queryKey: usageKeys.detail(projectId),
    queryFn: ({ signal }) => getUsage(projectId, signal),
  });
}

/** Read the usage again, for example after a turn or an AI edit used tokens. */
export function refreshUsage(client: QueryClient, projectId?: string): Promise<void> {
  return client.invalidateQueries({ queryKey: projectId === undefined ? usageKeys.all : usageKeys.detail(projectId) });
}

export function useUpdateBudget(projectId: string): ReturnType<typeof useMutation<Usage, Error, number>> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (budget: number) => updateBudget(projectId, budget),
    onSuccess: (usage) => client.setQueryData(usageKeys.detail(projectId), usage),
  });
}
