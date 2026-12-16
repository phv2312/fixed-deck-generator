import { EDITOR_TEXTS } from "@/features/deck-editor/texts";

/** The slides in a column, or in a row on a narrow screen. */
export function SlideRail({ children }: { children: React.ReactNode }): React.JSX.Element {
  return (
    <nav aria-label={EDITOR_TEXTS.slides} className="flex min-w-0 flex-col gap-2 md:w-48 md:flex-none md:max-h-[80vh] lg:h-full lg:max-h-none">
      <div className="flex gap-3 overflow-auto p-1 md:min-h-0 md:flex-col">{children}</div>
    </nav>
  );
}
