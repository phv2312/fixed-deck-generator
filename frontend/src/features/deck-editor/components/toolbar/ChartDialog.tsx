import AddOutlined from "@mui/icons-material/AddOutlined";
import DeleteOutlined from "@mui/icons-material/DeleteOutlined";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import IconButton from "@mui/material/IconButton";
import MenuItem from "@mui/material/MenuItem";
import TextField from "@mui/material/TextField";
import { Fragment, useState } from "react";

import {
  addCategory, addSeries, isChartValid, removeCategory, removeSeries, setCategory, setSeriesName, setValue, toChartChanges, toChartDraft,
} from "@/features/deck-editor/chart";
import type { ChartDraft } from "@/features/deck-editor/chart";
import { EDITOR_TEXTS } from "@/features/deck-editor/texts";
import { CHART_TYPES } from "@/features/deck-editor/types";
import type { ChartType, DeckElement } from "@/features/deck-editor/types";

const D = EDITOR_TEXTS.dialog;

interface ChartDialogProps {
  element: DeckElement;
  open: boolean;
  onClose: () => void;
  onSave: (changes: Record<string, unknown>) => void;
}

type SetDraft = React.Dispatch<React.SetStateAction<ChartDraft>>;

/** The grid: a column for each series, a row for each category. */
function DataGrid({ draft, setDraft }: { draft: ChartDraft; setDraft: SetDraft }): React.JSX.Element {
  const grid = { gridTemplateColumns: `minmax(0, 1.2fr) repeat(${draft.series.length.toString()}, minmax(0, 1fr)) auto` };
  return (
    <div className="grid items-center gap-2 pt-2" style={grid}>
      <span />
      {/* Series and categories have no id and the lists are replaced on each edit, so the index is the key. */}
      {draft.series.map((s, si) => (
        <div key={`name-${si.toString()}`} className="flex items-center">
          <TextField size="small" value={s.name} placeholder={D.seriesDefault(si + 1)}
            onChange={(event) => { const { value } = event.target; setDraft((d) => setSeriesName(d, si, value)); }}
            slotProps={{ htmlInput: { "aria-label": D.seriesName(si + 1) } }} />
          <IconButton size="small" aria-label={D.removeSeriesAt(si + 1)} disabled={draft.series.length <= 1}
            onClick={() => setDraft((d) => removeSeries(d, si))}><DeleteOutlined fontSize="small" /></IconButton>
        </div>
      ))}
      <span />
      {draft.categories.map((category, c) => (
        <Fragment key={`cat-${c.toString()}`}>
          <TextField size="small" value={category}
            onChange={(event) => { const { value } = event.target; setDraft((d) => setCategory(d, c, value)); }}
            slotProps={{ htmlInput: { "aria-label": D.categoryAt(c + 1) } }} />
          {draft.series.map((s, si) => {
            const bad = s.values[c] === undefined || s.values[c].trim() === "" || !Number.isFinite(Number(s.values[c]));
            return (
              <TextField key={`val-${si.toString()}-${c.toString()}`} size="small" value={s.values[c] ?? ""} error={bad}
                onChange={(event) => { const { value } = event.target; setDraft((d) => setValue(d, si, c, value)); }}
                slotProps={{ htmlInput: { "aria-label": D.value(si + 1, c + 1), inputMode: "decimal" } }} />
            );
          })}
          <IconButton size="small" aria-label={D.removeCategoryAt(c + 1)} disabled={draft.categories.length <= 1}
            onClick={() => setDraft((d) => removeCategory(d, c))}><DeleteOutlined fontSize="small" /></IconButton>
        </Fragment>
      ))}
    </div>
  );
}

function ChartForm({ element, onClose, onSave }: Omit<ChartDialogProps, "open">): React.JSX.Element {
  const [draft, setDraft] = useState(() => toChartDraft(element.props));
  const valid = isChartValid(draft);
  return (
    <>
      <DialogContent>
        <div className="flex gap-2 pt-2">
          <TextField select size="small" label={D.chartType} value={draft.type} sx={{ minWidth: 160 }}
            onChange={(event) => { const type = event.target.value as ChartType; setDraft((d) => ({ ...d, type })); }}>
            {CHART_TYPES.map((v) => <MenuItem key={v} value={v}>{v}</MenuItem>)}
          </TextField>
          <TextField size="small" label={D.unit} value={draft.unit}
            onChange={(event) => { const { value } = event.target; setDraft((d) => ({ ...d, unit: value })); }} />
        </div>
        <DataGrid draft={draft} setDraft={setDraft} />
        <div className="flex gap-2 pt-2">
          <Button size="small" startIcon={<AddOutlined />} onClick={() => setDraft(addCategory)}>{D.addCategory}</Button>
          <Button size="small" startIcon={<AddOutlined />} onClick={() => setDraft(addSeries)}>{D.addSeries}</Button>
        </div>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{D.cancel}</Button>
        <Button variant="contained" disabled={!valid} onClick={() => onSave(toChartChanges(draft, element.props))}>{D.save}</Button>
      </DialogActions>
    </>
  );
}

/** Edit the type, the categories and the series of a chart. The form mounts only while open, so its draft is fresh. */
export function ChartDialog(props: ChartDialogProps): React.JSX.Element {
  return (
    <Dialog open={props.open} onClose={props.onClose} maxWidth="md" fullWidth>
      <DialogTitle>{D.chartTitle}</DialogTitle>
      {props.open && <ChartForm element={props.element} onClose={props.onClose} onSave={props.onSave} />}
    </Dialog>
  );
}
