export type ToolStatus = "running" | "done" | "error";

export interface ToolCall {
  id: string;
  name: string;
  status: ToolStatus;
  duration_ms: number | null;
}

export interface Question {
  question: string;
  options: string[] | null;
  allow_multiple: boolean;
  free_text: boolean;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  tool_calls: ToolCall[];
  question: Question | null;
}

/** One uploaded picture. A message mentions it as `@<id>`. */
export interface Upload {
  id: string;
  name: string;
  alt: string;
  mime: string;
  width: number;
  height: number;
  url: string;
}

export interface ChatHistory {
  messages: ChatMessage[];
  running: boolean;
  pending_question: Question | null;
}

/** The events of a chat turn. See `StreamEvent` in decks/agents/models.py. */
export type StreamEvent =
  | { type: "run_started"; agent: string; phase: string }
  | { type: "status"; message: string }
  | { type: "token"; text: string }
  | { type: "tool_started"; name: string }
  | { type: "tool_finished"; name: string; ok: boolean }
  | ({ type: "question" } & Question)
  | { type: "plan_updated"; revision: number; slide_count: number; missing: string[] }
  | { type: "slide_ready"; index: number; total: number; slide_id: string; html: string; stood_in: boolean }
  | { type: "deck_ready"; built: number; failed: string[]; warnings: string[] }
  | {
      type: "usage";
      budget: number;
      input: number;
      cached_input: number;
      output: number;
      total: number;
      remaining: number;
      percent: number;
    }
  | { type: "error"; code: string; message: string }
  | { type: "done" };
