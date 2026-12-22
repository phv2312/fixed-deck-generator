/** A script that an agent wrote for a goal. It runs in the background. */
export interface Program {
  id: string;
  goal: string;
  status: "writing" | "running" | "waiting" | "done" | "failed" | "cancelled";
  /** The model calls that have an answer, and how many it may make before it asks. */
  calls: number;
  bound: number;
  result: string | null;
  error: string;
}
