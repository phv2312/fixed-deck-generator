import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef } from "react";

import { refreshChat } from "@/features/chat";
import { refreshDeck } from "@/features/deck-editor";
import { refreshPlan } from "@/features/interview";
import { invalidateProjects } from "@/features/projects";
import type { Phase } from "@/features/projects";
import { useRun, type Run } from "@/features/runs";
import { refreshUsage } from "@/features/usage";

interface DeckRun {
  run: Run | undefined;
  /** Read the project and its deck again: the run changed them. */
  refresh: () => void;
}

/** The writers of a project. Each time one finishes, the views of the project are read again. */
export function useDeckRun(projectId: string, phase: Phase): DeckRun {
  const client = useQueryClient();
  const building = phase === "generating";
  const { data: run, dataUpdatedAt } = useRun(projectId, building);
  const refresh = useCallback(() => {
    void invalidateProjects(client);
    void refreshPlan(client, projectId);
    void refreshDeck(client, projectId);
    void refreshUsage(client, projectId);
    void refreshChat(client, projectId);
  }, [client, projectId]);
  const running = run?.running ?? 0;
  const before = useRef(0);
  useEffect(() => {
    // A build can end between two reads, so the phase tells too.
    if (running < before.current || (building && run != null && running === 0)) {
      refresh();
    }
    before.current = running;
  }, [running, building, run, dataUpdatedAt, refresh]);
  return { run, refresh };
}
