import type { StreamEvent } from "@/features/chat/types";

const PLAN_EVENTS: ReadonlySet<StreamEvent["type"]> = new Set(["question", "plan_updated", "done"]);
/** The tools that start or stop writers, or change the slides of the plan. */
const RUN_TOOLS: ReadonlySet<string> = new Set(["delegate_task", "cancel_task", "add_plan_slides"]);

/** The plan and the project list may have changed. The end of `delegate_task` shows that the project builds. */
export function changesPlan(event: StreamEvent): boolean {
  return PLAN_EVENTS.has(event.type) || changesRun(event);
}

/** The writers of the deck may have changed. */
export function changesRun(event: StreamEvent): boolean {
  return event.type === "done" || (event.type === "tool_finished" && RUN_TOOLS.has(event.name));
}

/** The deck may have changed: the assistant built or edited it. */
export function changesDeck(event: StreamEvent): boolean {
  return event.type === "done" || (event.type === "tool_finished" && event.name === "set_theme");
}
