import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";

import { answerQuestion, cancelRun, getQuestions, getRun, retryRun } from "@/features/runs/api";
import type { Run, RunQuestion } from "@/features/runs/types";

const POLL_MS = 2000;

const runKey = (projectId: string): readonly string[] => ["run", projectId];
const questionsKey = (projectId: string): readonly string[] => [...runKey(projectId), "questions"];

/** True while writers run or the deck agent answers them. */
export function isBusy(run: Run | null | undefined): boolean {
  return run != null && (run.status === "running" || run.orchestrating);
}

/** The latest run of a project. It is read again and again while the deck builds or the run is busy. */
export function useRun(projectId: string, poll: boolean): ReturnType<typeof useQuery<Run | null>> {
  return useQuery({
    queryKey: runKey(projectId),
    queryFn: ({ signal }) => getRun(projectId, signal),
    refetchInterval: (query) => (poll || isBusy(query.state.data) ? POLL_MS : false),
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

export function refreshQuestions(client: QueryClient, projectId: string): Promise<void> {
  return client.invalidateQueries({ queryKey: questionsKey(projectId) });
}

/** The questions that wait for the user. A writer can ask one while it runs. */
export function useQuestions(projectId: string, poll: boolean): ReturnType<typeof useQuery<RunQuestion[]>> {
  return useQuery({
    queryKey: questionsKey(projectId),
    queryFn: async ({ signal }) => (await getQuestions(projectId, signal)).questions,
    refetchInterval: poll ? POLL_MS : false,
  });
}

export function useAnswerQuestion(projectId: string, onDone: () => void) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, answer }: { id: string; answer: string }) => answerQuestion(projectId, id, answer),
    onSuccess: ({ questions }) => {
      client.setQueryData(questionsKey(projectId), questions);
      void refreshRun(client, projectId); // the answer wakes the deck agent
      onDone();
    },
  });
}
