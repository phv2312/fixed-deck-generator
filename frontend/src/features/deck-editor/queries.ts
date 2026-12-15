import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";

import { aiEditSlide, getDeck, sendEdit } from "@/features/deck-editor/api";
import { STALE_CODE } from "@/features/deck-editor/constants";
import type { Deck, EditOp } from "@/features/deck-editor/types";
import { ApiError } from "@/shared/api";

const deckKey = (projectId: string): readonly unknown[] => ["deck-editor", projectId, "deck"];

/** Load the deck again. Call it when something other than the editor changed the deck. */
export function refreshDeck(client: QueryClient, projectId: string): Promise<void> {
  return client.invalidateQueries({ queryKey: deckKey(projectId) });
}

export function useRefreshDeck(projectId: string): () => Promise<void> {
  const client = useQueryClient();
  return () => refreshDeck(client, projectId);
}

export function useDeck(projectId: string): ReturnType<typeof useQuery<Deck>> {
  return useQuery({
    queryKey: deckKey(projectId),
    queryFn: ({ signal }) => getDeck(projectId, signal),
    refetchOnMount: "always",
  });
}

function reindex(slides: Deck["slides"]): Deck["slides"] {
  return slides.map((slide, index) => ({ ...slide, index }));
}

/** Show the order at once, so a slide does not jump back. Other edits wait for the server. */
function applyOptimistic(deck: Deck, op: EditOp): Deck {
  if (op.kind === "remove") return { ...deck, slides: reindex(deck.slides.filter((s) => s.index !== op.slide)) };
  if (op.kind !== "move") return deck;
  const slides = [...deck.slides];
  const [moved] = slides.splice(op.slide, 1);
  if (moved) slides.splice(op.to, 0, moved);
  return { ...deck, slides: reindex(slides) };
}

interface Context {
  previous: Deck | undefined;
}

/** One serial queue of edits. Each edit reads the newest revision when it starts. */
export function useEditDeck(projectId: string): {
  edit: (op: EditOp) => Promise<Deck>;
  isPending: boolean;
} {
  const client = useQueryClient();
  const key = deckKey(projectId);
  const mutation = useMutation<Deck, Error, EditOp, Context>({
    scope: { id: `deck-edit-${projectId}` },
    mutationFn: (op) => sendEdit(projectId, op, client.getQueryData<Deck>(key)?.revision ?? 0),
    onMutate: (op) => {
      const previous = client.getQueryData<Deck>(key);
      if (previous) client.setQueryData<Deck>(key, applyOptimistic(previous, op));
      return { previous };
    },
    onSuccess: (deck) => client.setQueryData<Deck>(key, deck),
    onError: (error, _op, context) => {
      if (context?.previous) client.setQueryData<Deck>(key, context.previous);
      if (error instanceof ApiError && error.code === STALE_CODE) void client.invalidateQueries({ queryKey: key });
    },
  });
  return { edit: (op) => mutation.mutateAsync(op), isPending: mutation.isPending };
}

/** Delete one slide. It waits in the queue of the edits, so it sends the newest revision and position. */
export function useDeleteSlide(projectId: string): ReturnType<typeof useMutation<unknown, Error, string>> {
  const client = useQueryClient();
  return useMutation<unknown, Error, string>({
    scope: { id: `deck-edit-${projectId}` },
    mutationFn: (slideId) => {
      const deck = client.getQueryData<Deck>(deckKey(projectId));
      const slide = deck?.slides.find((s) => s.id === slideId);
      if (!deck || !slide) return Promise.resolve(deck);
      return sendEdit(projectId, { kind: "remove", slide: slide.index }, deck.revision);
    },
    onSettled: () => refreshDeck(client, projectId),
  });
}

interface AiEditInput {
  slide: number;
  outerHtml: string;
  instruction: string;
}

/** Ask the AI to rewrite a fragment of a slide. It does not change the deck, so it has no queue. */
export function useAiEditSlide(projectId: string): ReturnType<typeof useMutation<{ outer_html: string }, Error, AiEditInput>> {
  return useMutation({
    mutationFn: (input: AiEditInput) => aiEditSlide(projectId, input.slide, input.outerHtml, input.instruction),
  });
}
