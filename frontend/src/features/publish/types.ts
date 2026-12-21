export type PublishHoldCode = "placeholder" | "layout" | "unchecked" | "no_verdict" | "findings" | "writing";

/** One thing that stops the publish. */
export interface Hold {
  id: string;
  code: PublishHoldCode;
  kind: "soft" | "fixed";
  slide_id: string | null;
  detail: string;
  overridden: boolean;
}

/** What stops the publish of one deck revision. */
export interface Readiness {
  revision: number;
  holds: Hold[];
}

export interface Publication {
  revision: number;
  published_at: string;
}
