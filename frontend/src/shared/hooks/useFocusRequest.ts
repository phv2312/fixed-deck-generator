import { useEffect, useRef, type RefObject } from "react";

/** Each new value of `request` moves the focus to the element and scrolls it into view. The first value asks for nothing. */
export function useFocusRequest(element: RefObject<HTMLElement | null>, request: number): void {
  const seen = useRef(request);
  useEffect(() => {
    if (request === seen.current) return;
    seen.current = request;
    element.current?.focus();
    element.current?.scrollIntoView({ block: "nearest" });
  }, [element, request]);
}
