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
  onKey: (event: KeyboardEvent) => void;
}

/** The page of one slide in a frame that scripts cannot run in. The parent reads its click and key events. */
export function SlideFrame({ src, title, width, height, onDocument, onPick, onEdit, onKey }: SlideFrameProps): React.JSX.Element {
  const [doc, setDoc] = useState<Document | null>(null);
  // The listeners sync React with the DOM of the frame, which React does not own.
  useEffect(() => {
    if (!doc) return;
    const target = (handler: (element: Element) => void) => (event: MouseEvent): void => {
      event.preventDefault();
      if (isElement(event.target)) handler(event.target);
    };
    const click = target(onPick);
    const dblclick = target(onEdit);
    doc.addEventListener("click", click);
    doc.addEventListener("dblclick", dblclick);
    doc.addEventListener("keydown", onKey);
    return () => {
      doc.removeEventListener("click", click);
      doc.removeEventListener("dblclick", dblclick);
      doc.removeEventListener("keydown", onKey);
    };
  }, [doc, onPick, onEdit, onKey]);
  return (
    <ScaledFrame src={src} title={title} width={width} height={height}
      onLoad={(frame) => {
        setDoc(frame.contentDocument);
        onDocument(frame.contentDocument);
      }} />
  );
}
