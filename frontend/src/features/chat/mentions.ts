import type { Upload } from "@/features/chat/types";

const MENTION = /(@u\d+\b)/;
/** An `@` that starts a word, with what the user typed after it, up to the caret. */
const OPEN_MENTION = /(?:^|\s)@([\w.-]*)$/;

export interface MentionQuery {
  /** Position of the `@` in the text. */
  start: number;
  term: string;
}

export interface TextPart {
  /** Position in the text, so it is stable as a key. */
  at: number;
  text: string;
  upload?: Upload;
}

export function openMention(text: string, caret: number): MentionQuery | null {
  const found = OPEN_MENTION.exec(text.slice(0, caret));
  if (!found) return null;
  const term = found[1] ?? "";
  return { start: caret - term.length - 1, term };
}

export function matching(uploads: Upload[], term: string): Upload[] {
  const needle = term.toLowerCase();
  return uploads.filter((u) => u.id.startsWith(needle) || u.name.toLowerCase().includes(needle));
}

/** Cut a message into plain text and the mentions of pictures that exist. */
export function splitMentions(text: string, uploads: Upload[]): TextPart[] {
  let at = 0;
  return text.split(MENTION).map((piece) => {
    const part: TextPart = { at, text: piece, upload: uploads.find((u) => `@${u.id}` === piece) };
    at += piece.length;
    return part;
  });
}

/** Add a mention at the end of a draft. */
export function appendMention(text: string, id: string): string {
  const gap = text === "" || /\s$/.test(text) ? "" : " ";
  return `${text}${gap}@${id} `;
}
