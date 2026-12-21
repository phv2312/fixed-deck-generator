import { useQueryClient } from "@tanstack/react-query";

import { changesDeck, changesPlan, changesRun, useChatTurn, type ChatTurn } from "@/features/chat";
import { refreshDeck } from "@/features/deck-editor";
import { refreshPlan } from "@/features/interview";
import { invalidateProjects } from "@/features/projects";
import { refreshRun } from "@/features/runs";
import { refreshUsage } from "@/features/usage";

const BUDGET_ERROR_CODE = "TokenBudgetExceededError";

/** The chat turn of a project. Each event that changes the plan or the deck refreshes the views of it. */
export function useProjectTurn(projectId: string): ChatTurn {
  const client = useQueryClient();
  return useChatTurn({
    projectId,
    onEvent: (event) => {
      if (changesPlan(event)) {
        void refreshPlan(client, projectId);
        void invalidateProjects(client);
      }
      if (changesDeck(event)) void refreshDeck(client, projectId);
      if (changesRun(event)) void refreshRun(client, projectId);
      if (event.type === "usage" || event.type === "done") void refreshUsage(client, projectId);
    },
    // Another tab can have used the budget, so the tab shows the blocked state after the refusal.
    onError: (code) => {
      if (code === BUDGET_ERROR_CODE) void refreshUsage(client, projectId);
    },
  });
}
