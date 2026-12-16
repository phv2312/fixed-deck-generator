import { apiRequest, apiText } from "@/shared/api";
import type { Deck, EditOp, RawDeck } from "@/features/deck-editor/types";

const base = (projectId: string): string => `/api/v1/projects/${projectId}/deck`;

function toDeck(raw: RawDeck): Deck {
  return { ...raw, slides: raw.slides.map((slide, index) => ({ id: slide.id, index })) };
}

export async function getDeck(projectId: string, signal?: AbortSignal): Promise<Deck> {
  return toDeck(await apiRequest<RawDeck>(base(projectId), { signal }));
}

/** URL of the HTML of one slide. A new revision makes the browser load the new version. */
export function slideHtmlUrl(projectId: string, index: number, revision: string | number): string {
  return `${base(projectId)}/slides/${index}/html?rev=${revision}`;
}

/** URL of one slide of a deck, at the revision of the deck. */
export function slideUrl(projectId: string, deck: Deck, index: number): string {
  return slideHtmlUrl(projectId, index, deck.revision);
}

async function request(projectId: string, op: EditOp, baseRevision: number): Promise<RawDeck> {
  const base_revision = baseRevision;
  const slides = `${base(projectId)}/slides`;
  switch (op.kind) {
    case "save":
      return apiRequest(`${slides}/${op.slide}`, { method: "PUT", body: { html: op.html, base_revision } });
    case "add":
      return apiRequest(slides, { method: "POST", body: { mode: op.mode, index: op.index, instruction: op.instruction, base_revision } });
    case "move":
      return apiRequest(`${slides}/${op.slide}/move`, { method: "POST", body: { to: op.to, base_revision } });
    case "remove":
      return apiRequest(`${slides}/${op.slide}`, { method: "DELETE", query: { base_revision } });
  }
}

/** Send one edit with the base revision. It returns the new deck. */
export async function sendEdit(projectId: string, op: EditOp, baseRevision: number): Promise<Deck> {
  return toDeck(await request(projectId, op, baseRevision));
}

/** Ask the AI to change one fragment of a slide. The server keeps nothing. */
export function aiEditSlide(projectId: string, index: number, outerHtml: string, instruction: string): Promise<{ outer_html: string }> {
  return apiRequest(`${base(projectId)}/slides/${index}/ai-edit`, {
    method: "POST",
    body: { outer_html: outerHtml, instruction },
  });
}

/** The page of a slide that is not saved yet, as the server renders it. */
export function previewSlidePage(projectId: string, html: string, number: number, signal?: AbortSignal): Promise<string> {
  return apiText(`${base(projectId)}/slides/preview`, { method: "POST", body: { html, number }, signal });
}
