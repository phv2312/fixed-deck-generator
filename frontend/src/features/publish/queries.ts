import { useMutation, useQuery, useQueryClient, type UseMutationResult, type UseQueryResult } from "@tanstack/react-query";

import { getHolds, getPublication, overrideHold, publishDeck, reviewDeck } from "@/features/publish/api";
import type { Publication, Readiness } from "@/features/publish/types";

const publishKey = (projectId: string): readonly string[] => ["publish", projectId];
const holdsKey = (projectId: string): readonly string[] => [...publishKey(projectId), "holds"];
const publicationKey = (projectId: string): readonly string[] => [...publishKey(projectId), "publication"];

/** What stops the publish. It is read again each time it is shown: the deck can change meanwhile. */
export function useHolds(projectId: string): UseQueryResult<Readiness> {
  return useQuery({ queryKey: holdsKey(projectId), queryFn: ({ signal }) => getHolds(projectId, signal), gcTime: 0 });
}

export function usePublication(projectId: string): UseQueryResult<Publication | null> {
  return useQuery({ queryKey: publicationKey(projectId), queryFn: ({ signal }) => getPublication(projectId, signal), gcTime: 0 });
}

function useHoldsAction<T>(projectId: string, action: (input: T) => Promise<Readiness>): UseMutationResult<Readiness, Error, T> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: action,
    onSuccess: (readiness) => client.setQueryData(holdsKey(projectId), readiness),
  });
}

export function useOverrideHold(projectId: string): UseMutationResult<Readiness, Error, string> {
  return useHoldsAction(projectId, (holdId: string) => overrideHold(projectId, holdId));
}

export function useReviewDeck(projectId: string): UseMutationResult<Readiness, Error, void> {
  return useHoldsAction(projectId, () => reviewDeck(projectId));
}

/** Publish once. After a failure the state is read again; the publish is not sent again. */
export function usePublishDeck(projectId: string): UseMutationResult<Publication, Error, number> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (revision: number) => publishDeck(projectId, revision),
    onSettled: () => client.invalidateQueries({ queryKey: publishKey(projectId) }),
  });
}
