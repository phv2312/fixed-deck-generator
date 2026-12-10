import { useState, type KeyboardEvent } from "react";

import { matching, openMention } from "@/features/chat/mentions";
import type { Upload } from "@/features/chat/types";

export interface Draft {
  text: string;
  caret: number;
}

export interface MentionMenu {
  options: Upload[];
  active: number;
  pick: (upload: Upload) => void;
  /** Handle the keys of the open menu. Return true when the key is used. */
  onKeyDown: (event: KeyboardEvent) => boolean;
}

/** The list of pictures that opens while the user types `@`. */
export function useMentionMenu(draft: Draft, uploads: Upload[], onChange: (draft: Draft) => void): MentionMenu {
  const [index, setIndex] = useState(0);
  const [dismissed, setDismissed] = useState<number | null>(null);
  const query = openMention(draft.text, draft.caret);
  const options = query && query.start !== dismissed ? matching(uploads, query.term) : [];
  const active = Math.min(index, Math.max(options.length - 1, 0));

  const pick = (upload: Upload): void => {
    if (!query) return;
    const head = `${draft.text.slice(0, query.start)}@${upload.id} `;
    onChange({ text: head + draft.text.slice(draft.caret), caret: head.length });
    setIndex(0);
  };

  const onKeyDown = (event: KeyboardEvent): boolean => {
    const chosen = options[active];
    if (!query || !chosen) return false;
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step) setIndex((active + step + options.length) % options.length);
    else if (event.key === "Enter" || event.key === "Tab") pick(chosen);
    else if (event.key === "Escape") setDismissed(query.start);
    else return false;
    event.preventDefault();
    return true;
  };

  return { options, active, pick, onKeyDown };
}
