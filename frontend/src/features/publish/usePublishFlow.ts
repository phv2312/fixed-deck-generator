import { useHolds, useOverrideHold, usePublishDeck, useReviewDeck } from "@/features/publish/queries";
import type { Hold, Readiness } from "@/features/publish/types";

export interface PublishFlow {
  readiness: Readiness | undefined;
  /** The holds that still stop the publish. */
  open: Hold[];
  busy: boolean;
  /** The last failure of a read or of an action. */
  error: Error | null;
  override: ReturnType<typeof useOverrideHold>;
  review: ReturnType<typeof useReviewDeck>;
  publish: ReturnType<typeof usePublishDeck>;
}

/** The holds of the deck and what the user can do about them. */
export function usePublishFlow(projectId: string): PublishFlow {
  const holds = useHolds(projectId);
  const override = useOverrideHold(projectId);
  const review = useReviewDeck(projectId);
  const publish = usePublishDeck(projectId);
  const readiness = holds.data;
  return {
    readiness,
    open: readiness?.holds.filter((hold) => !hold.overridden) ?? [],
    busy: [holds.isFetching, override.isPending, review.isPending, publish.isPending].includes(true),
    error: holds.error ?? override.error ?? review.error ?? publish.error,
    override,
    review,
    publish,
  };
}
