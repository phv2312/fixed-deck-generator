import List from "@mui/material/List";
import ListItemButton from "@mui/material/ListItemButton";
import ListItemText from "@mui/material/ListItemText";
import TextField from "@mui/material/TextField";
import { useState } from "react";

import { TemplateGrid } from "@/features/template-library/components/TemplateGrid";
import { LIBRARY_TEXTS } from "@/features/template-library/texts";
import type { SlideTemplate } from "@/features/template-library/types";
import type { DeckTheme } from "@/shared/api";

interface TemplateBrowserProps {
  templates: SlideTemplate[];
  theme: DeckTheme;
  size: { width: number; height: number };
  selectedId: string | null;
  onSelect: (id: string) => void;
  searchRef: React.Ref<HTMLInputElement>;
}

/** The families and the search box beside the preview cards. */
export function TemplateBrowser({ templates, searchRef, ...grid }: TemplateBrowserProps): React.JSX.Element {
  const [family, setFamily] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const needle = search.trim().toLowerCase();
  const shown = templates.filter(
    (t) => (family === null || t.family === family) && `${t.id} ${t.title} ${t.description}`.toLowerCase().includes(needle),
  );
  const families = [null, ...new Set(templates.map((t) => t.family))];
  return (
    <div className="flex shrink-0 flex-col gap-4 md:flex-row lg:min-h-0 lg:flex-1 lg:shrink">
      <div className="flex flex-col gap-2 md:w-48 md:flex-none">
        <TextField size="small" inputRef={searchRef} label={LIBRARY_TEXTS.search} value={search} onChange={(e) => setSearch(e.target.value)} />
        <List dense aria-label={LIBRARY_TEXTS.families} className="flex overflow-x-auto md:block">
          {families.map((name) => (
            <ListItemButton key={name ?? ""} selected={name === family} aria-pressed={name === family}
              onClick={() => setFamily(name)} sx={{ flex: "none" }}>
              <ListItemText primary={name === null ? LIBRARY_TEXTS.allFamilies : (LIBRARY_TEXTS.familyNames[name] ?? name)} />
            </ListItemButton>
          ))}
        </List>
      </div>
      <div className="flex-1 lg:overflow-y-auto">
        <TemplateGrid templates={shown} {...grid} />
      </div>
    </div>
  );
}
