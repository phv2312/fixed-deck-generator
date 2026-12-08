import { ApiError, errorText } from "@/shared/api";

/** User-facing text of the template library. Each string lives here. */
export const LIBRARY_TEXTS = {
  title: "Add a slide",
  search: "Search templates",
  families: "Families",
  allFamilies: "All",
  familyNames: {
    analytics: "Analytics", body: "Text and tables", decisions: "Decisions", diagram: "Diagrams",
    layout: "Layout", pictures: "Pictures", programme: "Programme",
  } as Readonly<Record<string, string>>,
  list: "Templates",
  empty: { title: "No template matches", hint: "Search for another word, or pick another family." },
  pick: "Pick a template to see what it is for.",
  placeholder: "The slide comes with placeholder content. Replace it on the slide after you add it.",
  add: "Add slide",
  adding: "Adding the slide",
  errors: {
    TurnInProgressError: "The assistant is working on this deck. Add the slide when it is done.",
    StaleDeckRevisionError: "The deck changed somewhere else. It was reloaded. Add the slide again.",
    DeckNotReadyError: "The deck is not built yet. Add slides when the build is done.",
    SlideNotFoundError: "The slide before this position is gone. Close this window and try again.",
  } as Readonly<Record<string, string>>,
} as const;

export function addErrorText(error: unknown): string {
  const own = error instanceof ApiError ? LIBRARY_TEXTS.errors[error.code] : undefined;
  return own ?? errorText(error);
}
