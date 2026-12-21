export type HoldCode = "provider" | "budget" | "crashed" | "error";

export interface SlideTask {
  slide_id: string;
  status: "queued" | "writing" | "done" | "held";
  hold: HoldCode | null;
  html: string | null;
}

/** One generation of the deck. It goes on in the background while `status` is `running`. */
export interface Run {
  id: string;
  status: "running" | "done" | "cancelled" | "failed";
  slides: SlideTask[];
  kept: string[];
}
