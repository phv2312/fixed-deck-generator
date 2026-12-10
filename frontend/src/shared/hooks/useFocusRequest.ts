import { useEffect, type RefObject } from "react";

/** Each new value of `request` moves the focus to the element and scrolls it into view. Zero asks for nothing. */
export function useFocusRequest(element: RefObject<HTMLElement | null>, request: number): void {
  useEffect(() => {
    if (request === 0) return;
    element.current?.focus();
    element.current?.scrollIntoView({ block: "nearest" });
  }, [element, request]);
}
