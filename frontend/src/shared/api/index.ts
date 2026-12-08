export { apiRequest, apiText, apiUrl, responseError } from "@/shared/api/client";
export type { RequestOptions } from "@/shared/api/client";
export { errorText } from "@/shared/api/errorText";
export { ApiError } from "@/shared/api/errors";
export { streamRequest } from "@/shared/api/stream";

/** The theme of a deck, as the API names it. */
export type DeckTheme = "green" | "orange";
