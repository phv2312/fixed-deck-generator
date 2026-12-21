import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";

import { cancelRun, getRun, retryRun } from "@/features/runs/api";
import type { Run } from "@/features/runs/types";

const POLL_MS = 2000;

const runKey = (projectId: string): readonly string[] => ["run", projectId];

/** The latest run of a project. It is read again and again while the deck builds or the run goes on. */
export function useRun(projectId: string, poll: boolean): ReturnType<typeof useQuery<Run | null>> {
  return useQuery({
    queryKey: runKey(projectId),
    queryFn: ({ signal }) => getRun(projectId, signal),
    refetchInterval: (query) => (poll || query.state.data?.status === "running" ? POLL_MS : false),
  });
}

/** Read the run again, for example after a chat turn that started one. */
export function refreshRun(client: QueryClient, projectId: string): Promise<void> {
  return client.invalidateQueries({ queryKey: runKey(projectId) });
}

function useRunAction(projectId: string, action: (id: string) => Promise<Run | null>, onDone: () => void): ReturnType<typeof useMutation<Run | null, Error, void>> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => action(projectId),
    onSuccess: async (run) => {
      await client.cancelQueries({ queryKey: runKey(projectId) }); // a late poll must not undo the answer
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
