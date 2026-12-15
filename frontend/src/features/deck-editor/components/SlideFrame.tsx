import { useEffect, useState } from "react";

import { isElement } from "@/features/deck-editor/slideDom";
import { ScaledFrame } from "@/shared/ui";

interface SlideFrameProps {
  src: string;
  title: string;
  width: number;
  height: number;
  /** The document of the page, each time the frame loads. */
  onDocument: (doc: Document | null) => void;
  onPick: (target: Element) => void;
  onEdit: (target: Element) => void;
  /** The element under the mouse, or null when the mouse leaves the page. */
  onHover: (target: Element | null) => void;
  onKey: (event: KeyboardEvent) => void;
}

/** The page of one slide in a frame that scripts cannot run in. The parent reads its mouse and key events. */
export function SlideFrame({ src, title, width, height, onDocument, onPick, onEdit, onHover, onKey }: SlideFrameProps): React.JSX.Element {
  const [doc, setDoc] = useState<Document | null>(null);
  // The listeners sync React with the DOM of the frame, which React does not own.
  useEffect(() => {
    if (!doc) return;
    const target = (handler: (element: Element) => void) => (event: MouseEvent): void => {
      event.preventDefault();
      if (isElement(event.target)) handler(event.target);
    };
    const pick = target(onPick);
    const edit = target(onEdit);
    // A click selects the unit and starts to edit it when it holds text.
    const click = (event: MouseEvent): void => {
      pick(event);
      edit(event);
    };
    const move = (event: MouseEvent): void => onHover(isElement(event.target) ? event.target : null);
    const leave = (event: MouseEvent): void => {
      if (event.relatedTarget === null) onHover(null);
    };
    doc.addEventListener("click", click);
    doc.addEventListener("mousemove", move);
    doc.addEventListener("mouseout", leave);
    doc.addEventListener("keydown", onKey);
    return () => {
      doc.removeEventListener("click", click);
      doc.removeEventListener("mousemove", move);
      doc.removeEventListener("mouseout", leave);
      doc.removeEventListener("keydown", onKey);
    };
  }, [doc, onPick, onEdit, onHover, onKey]);
  return (
    <ScaledFrame src={src} title={title} width={width} height={height}
      onLoad={(frame) => {
        setDoc(frame.contentDocument);
        onDocument(frame.contentDocument);
      }} />
  );
}
