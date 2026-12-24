import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";

import { cancelRun, getRun } from "@/features/runs/api";
import type { Run } from "@/features/runs/types";

const POLL_MS = 2000;

const runKey = (projectId: string): readonly string[] => ["run", projectId];

/** True while writers run. */
export function isBusy(run: Run | undefined): boolean {
  return run != null && run.running > 0;
}

/** The writers of a project. Read again and again while the deck builds or writers run. */
export function useRun(projectId: string, poll: boolean): ReturnType<typeof useQuery<Run>> {
  return useQuery({
    queryKey: runKey(projectId),
    queryFn: ({ signal }) => getRun(projectId, signal),
    refetchInterval: (query) => (poll || isBusy(query.state.data) ? POLL_MS : false),
  });
}

/** Read the writers again, for example after a chat turn that started one. */
export function refreshRun(client: QueryClient, projectId: string): Promise<void> {
  return client.invalidateQueries({ queryKey: runKey(projectId) });
}

export function useCancelRun(projectId: string, onDone: () => void): ReturnType<typeof useMutation<Run, Error, void>> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => cancelRun(projectId),
    onSuccess: async (run) => {
      await client.cancelQueries({ queryKey: runKey(projectId) }); // a late poll must not undo the answer
      client.setQueryData(runKey(projectId), run);
      onDone();
    },
  });
}
