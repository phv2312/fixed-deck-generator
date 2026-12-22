import { useMutation, useQuery, useQueryClient, type UseMutationResult, type UseQueryResult } from "@tanstack/react-query";

import { cancelProgram, getProgram, startProgram } from "@/features/programs/api";
import type { Program } from "@/features/programs/types";

const POLL_MS = 2000;

const programKey = (projectId: string): readonly string[] => ["program", projectId];

/** True while the program works without the user. */
export function isWorking(program: Program | null | undefined): boolean {
  return program?.status === "writing" || program?.status === "running";
}

export function useProgram(projectId: string): UseQueryResult<Program | null> {
  return useQuery({
    queryKey: programKey(projectId),
    queryFn: ({ signal }) => getProgram(projectId, signal),
    refetchInterval: (query) => (isWorking(query.state.data) ? POLL_MS : false),
  });
}

/** Read the program again, for example after the answer to its question. */
export function useRefreshProgram(projectId: string): () => void {
  const client = useQueryClient();
  return () => void client.invalidateQueries({ queryKey: programKey(projectId) });
}

function useProgramAction<T>(projectId: string, action: (input: T) => Promise<Program | null>): UseMutationResult<Program | null, Error, T> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: action,
    onSuccess: async (program) => {
      await client.cancelQueries({ queryKey: programKey(projectId) }); // a late poll must not undo the answer
      client.setQueryData(programKey(projectId), program);
    },
  });
}

export function useStartProgram(projectId: string): UseMutationResult<Program | null, Error, string> {
  return useProgramAction(projectId, (goal: string) => startProgram(projectId, goal));
}

export function useCancelProgram(projectId: string): UseMutationResult<Program | null, Error, void> {
  return useProgramAction(projectId, () => cancelProgram(projectId));
}
