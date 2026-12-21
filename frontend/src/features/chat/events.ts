import type { StreamEvent } from "@/features/chat/types";

const PLAN_EVENTS: ReadonlySet<StreamEvent["type"]> = new Set(["question", "plan_updated", "done"]);
/** The tools that start, change or stop writers, or ask the user a question. */
const RUN_TOOLS: ReadonlySet<string> = new Set(["spawn_writer", "steer", "close", "ask_user"]);

/** The plan and the project list may have changed. The end of `spawn_writer` shows that the project builds. */
export function changesPlan(event: StreamEvent): boolean {
  return PLAN_EVENTS.has(event.type) || changesRun(event);
}

/** A run of the deck or a question for the user may have changed. */
export function changesRun(event: StreamEvent): boolean {
  return event.type === "done" || (event.type === "tool_finished" && RUN_TOOLS.has(event.name));
}

/** The deck may have changed: the assistant built or edited it. */
export function changesDeck(event: StreamEvent): boolean {
  return event.type === "done" || (event.type === "tool_finished" && event.name === "set_theme");
}
