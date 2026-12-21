import type { StreamEvent } from "@/features/chat/types";

const PLAN_EVENTS: ReadonlySet<StreamEvent["type"]> = new Set(["question", "plan_updated", "slide_ready", "deck_ready", "done"]);
const DECK_EVENTS: ReadonlySet<StreamEvent["type"]> = new Set(["deck_ready", "done"]);

/** The plan and the project list may have changed. The end of `generate_deck` shows that the project builds. */
export function changesPlan(event: StreamEvent): boolean {
  return PLAN_EVENTS.has(event.type) || startsRun(event);
}

/** A run of the deck may have started or ended. */
export function changesRun(event: StreamEvent): boolean {
  return event.type === "done" || startsRun(event);
}

function startsRun(event: StreamEvent): boolean {
  return event.type === "tool_finished" && event.name === "generate_deck";
}

/** The deck may have changed: the assistant built or edited it. */
export function changesDeck(event: StreamEvent): boolean {
  return DECK_EVENTS.has(event.type);
}
