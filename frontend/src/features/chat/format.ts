import type { ToolCall } from "@/features/chat/types";

export function countTools(calls: ToolCall[]): { running: number; failed: number } {
  return {
    running: calls.filter((call) => call.status === "running").length,
    failed: calls.filter((call) => call.status === "error").length,
  };
}
