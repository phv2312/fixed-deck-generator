import CheckCircle from "@mui/icons-material/CheckCircle";
import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";

import { templateHtmlUrl } from "@/features/template-library/api";
import { LIBRARY_TEXTS } from "@/features/template-library/texts";
import type { SlideTemplate } from "@/features/template-library/types";
import type { DeckTheme } from "@/shared/api";
import { EmptyState, ScaledFrame } from "@/shared/ui";

interface TemplateGridProps {
  templates: SlideTemplate[];
  /** Theme and size of the deck, so a preview looks like the slide that gets added. */
  theme: DeckTheme;
  size: { width: number; height: number };
  selectedId: string | null;
  onSelect: (id: string) => void;
}

interface CardProps extends Pick<TemplateGridProps, "theme" | "size" | "onSelect"> {
  template: SlideTemplate;
  selected: boolean;
}

/** A native radio button, so the browser gives the arrow keys and one tab stop for the group. */
function Card({ template, selected, theme, size, onSelect }: CardProps): React.JSX.Element {
  return (
    <Box
      component="label"
      sx={{ position: "relative", display: "block", p: 0.5, cursor: "pointer", borderStyle: "solid", borderWidth: 2,
        borderColor: selected ? "primary.main" : "divider", borderRadius: 1,
        "&:has(:focus-visible)": { outline: 2, outlineStyle: "solid", outlineColor: "primary.main", outlineOffset: 2 } }}
    >
      <Box component="input" type="radio" name="template" aria-label={template.title} checked={selected}
        onChange={() => onSelect(template.id)} className="absolute inset-0 m-0 cursor-pointer opacity-0" />
      <ScaledFrame src={templateHtmlUrl(template.id, theme)} title={template.title} width={size.width} height={size.height} lazy />
      <Box component="span" className="flex items-center justify-between gap-2 px-1">
        <Typography variant="body2" component="span" sx={{ fontWeight: selected ? 700 : 400 }}>{template.title}</Typography>
        <CheckCircle fontSize="small" color="primary" sx={{ visibility: selected ? "visible" : "hidden" }} />
      </Box>
    </Box>
  );
}

/** The preview cards. A preview loads only when it comes near the screen. */
export function TemplateGrid({ templates, selectedId, ...card }: TemplateGridProps): React.JSX.Element {
  if (templates.length === 0) return <EmptyState title={LIBRARY_TEXTS.empty.title} hint={LIBRARY_TEXTS.empty.hint} />;
  return (
    <div role="radiogroup" aria-label={LIBRARY_TEXTS.list} className="grid grid-cols-1 content-start gap-4 p-1 sm:grid-cols-2">
      {templates.map((template) => (
        <Card key={template.id} {...card} template={template} selected={template.id === selectedId} />
      ))}
    </div>
  );
}
