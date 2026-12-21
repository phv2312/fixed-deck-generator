import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { cancelRun, getRun, retryRun } from "@/features/runs/api";
import type { Run } from "@/features/runs/types";

const POLL_MS = 2000;

const runKey = (projectId: string): readonly string[] => ["run", projectId];

/** The latest run of a project. `poll` reads it again and again, while the deck builds. */
export function useRun(projectId: string, poll: boolean): ReturnType<typeof useQuery<Run | null>> {
  return useQuery({
    queryKey: runKey(projectId),
    queryFn: ({ signal }) => getRun(projectId, signal),
    refetchInterval: poll ? POLL_MS : false,
  });
}

function useRunAction(projectId: string, action: (id: string) => Promise<Run | null>, onDone: () => void): ReturnType<typeof useMutation<Run | null, Error, void>> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => action(projectId),
    onSuccess: (run) => {
      client.setQueryData(runKey(projectId), run);
      onDone();
    },
  });
}

export function useCancelRun(projectId: string, onDone: () => void): ReturnType<typeof useRunAction> {
  return useRunAction(projectId, cancelRun, onDone);
}

export function useRetryRun(projectId: string, onDone: () => void): ReturnType<typeof useRunAction> {
  return useRunAction(projectId, retryRun, onDone);
}
