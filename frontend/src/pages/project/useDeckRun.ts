import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect } from "react";

import { refreshDeck } from "@/features/deck-editor";
import { refreshPlan } from "@/features/interview";
import { invalidateProjects } from "@/features/projects";
import type { Phase } from "@/features/projects";
import { useRun, type Run } from "@/features/runs";
import { refreshUsage } from "@/features/usage";

interface DeckRun {
  run: Run | null | undefined;
  /** Read the project and its deck again: the run changed them. */
  refresh: () => void;
}

/** The run of a project. When a build ends, the views of the project are read again. */
export function useDeckRun(projectId: string, phase: Phase): DeckRun {
  const client = useQueryClient();
  const building = phase === "generating";
  const { data: run, dataUpdatedAt } = useRun(projectId, building);
  const refresh = useCallback(() => {
    void invalidateProjects(client);
    void refreshPlan(client, projectId);
    void refreshDeck(client, projectId);
    void refreshUsage(client, projectId);
  }, [client, projectId]);
  const ended = building && run != null && run.status !== "running";
  useEffect(() => {
    if (ended) refresh();
  }, [ended, dataUpdatedAt, refresh]);
  return { run, refresh };
}
