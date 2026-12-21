import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef } from "react";

import { refreshChat } from "@/features/chat";
import { refreshDeck } from "@/features/deck-editor";
import { refreshPlan } from "@/features/interview";
import { invalidateProjects } from "@/features/projects";
import type { Phase } from "@/features/projects";
import { isBusy, refreshQuestions, useRun, type Run } from "@/features/runs";
import { refreshUsage } from "@/features/usage";

interface DeckRun {
  run: Run | null | undefined;
  /** Read the project and its deck again: the run changed them. */
  refresh: () => void;
}

/** The run of a project. When its writers or the deck agent finish, the views of the project are read again. */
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
    void refreshQuestions(client, projectId);
  }, [client, projectId]);
  const busy = isBusy(run);
  const wasBusy = useRef(false);
  useEffect(() => {
    // A build can end between two reads, so the phase tells too.
    if (!busy && (wasBusy.current || (building && run != null))) {
      refresh();
    }
    wasBusy.current = busy;
  }, [busy, building, run, dataUpdatedAt, refresh]);
  return { run, refresh };
}
