import { useMutation, useQuery } from "@tanstack/react-query";

import { addSlide, listTemplates } from "@/features/template-library/api";
import type { NewSlide, SlideCreated, TemplatePage } from "@/features/template-library/types";

export function useTemplates(): ReturnType<typeof useQuery<TemplatePage>> {
  return useQuery({
    queryKey: ["template-library", "templates"],
    queryFn: ({ signal }) => listTemplates(signal),
  });
}

/** Add one slide. The caller reloads the deck, which another feature owns. */
export function useAddSlide(projectId: string): ReturnType<typeof useMutation<SlideCreated, Error, NewSlide>> {
  return useMutation<SlideCreated, Error, NewSlide>({
    mutationFn: (slide) => addSlide(projectId, slide),
  });
}
