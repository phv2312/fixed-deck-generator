export type HoldCode = "provider" | "budget" | "crashed" | "error" | "report" | "question" | "stalled";

export interface SlideTask {
  slide_id: string;
  status: "queued" | "writing" | "reviewing" | "done" | "held";
  hold: HoldCode | null;
  html: string | null;
  reason: string;
  rule: string;
}

/** A question that waits for the user. */
export interface RunQuestion {
  id: string;
  text: string;
  options: string[];
  slide_id: string | null;
}

/** One generation of the deck. It goes on in the background while `status` is `running`. */
export interface Run {
  id: string;
  status: "running" | "done" | "cancelled" | "failed";
  slides: SlideTask[];
  kept: string[];
  /** The deck agent answers the reports of the writers. */
  orchestrating: boolean;
}
