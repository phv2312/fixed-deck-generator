import { useMutation, useQuery, useQueryClient, type UseMutationResult, type UseQueryResult } from "@tanstack/react-query";

import { getMemory, setDirectives } from "@/features/memory/api";
import type { Memory } from "@/features/memory/types";

const memoryKey = (projectId: string): readonly string[] => ["memory", projectId];

export function useMemory(projectId: string): UseQueryResult<Memory> {
  return useQuery({ queryKey: memoryKey(projectId), queryFn: ({ signal }) => getMemory(projectId, signal), gcTime: 0 });
}

function useMemoryAction<T>(projectId: string, action: (input: T) => Promise<Memory>): UseMutationResult<Memory, Error, T> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: action,
    onSuccess: (memory) => client.setQueryData(memoryKey(projectId), memory),
  });
}

export function useSetDirectives(projectId: string): UseMutationResult<Memory, Error, string[]> {
  return useMemoryAction(projectId, (directives: string[]) => setDirectives(projectId, directives));
}
