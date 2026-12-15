import AutoAwesome from "@mui/icons-material/AutoAwesome";
import ContentCopy from "@mui/icons-material/ContentCopy";
import DeleteOutline from "@mui/icons-material/Delete";
import Redo from "@mui/icons-material/Redo";
import TableChartOutlined from "@mui/icons-material/TableChartOutlined";
import Undo from "@mui/icons-material/Undo";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Divider from "@mui/material/Divider";
import IconButton from "@mui/material/IconButton";
import Menu from "@mui/material/Menu";
import MenuItem from "@mui/material/MenuItem";
import Paper from "@mui/material/Paper";
import Typography from "@mui/material/Typography";
import { useState } from "react";

import { AiEditDialog } from "@/features/deck-editor/components/AiEditDialog";
import type { DeckEditorState } from "@/features/deck-editor/hooks/useDeckEditor";
import { EDITOR_TEXTS } from "@/features/deck-editor/texts";
import type { TableOp } from "@/features/deck-editor/types";

const B = EDITOR_TEXTS.bar;
const TABLE_OPS = Object.keys(B.tableOps) as TableOp[];

/** The save state of the slide. */
export function EditorStatus({ editor }: { editor: DeckEditorState }): React.JSX.Element {
  return (
    <Typography variant="caption" color="text.secondary" role="status" noWrap>
      {editor.saving ? B.saving : B.saved}
    </Typography>
  );
}

function TableMenu({ editor }: { editor: DeckEditorState }): React.JSX.Element {
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  return (
    <>
      <IconButton aria-label={B.table} title={B.table} aria-haspopup="menu" disabled={editor.kind !== "cell"}
        onClick={(event) => setAnchor(event.currentTarget)}>
        <TableChartOutlined />
      </IconButton>
      <Menu anchorEl={anchor} open={anchor !== null} onClose={() => setAnchor(null)}>
        {TABLE_OPS.map((op) => (
          <MenuItem key={op} onClick={() => {
            setAnchor(null);
            editor.table(op);
          }}>{B.tableOps[op]}</MenuItem>
        ))}
      </Menu>
    </>
  );
}

interface EditorBarProps {
  editor: DeckEditorState;
  /** Opens the chat sidebar, so the user can talk to the assistant. */
  onAskAi: () => void;
}

/** One short bar: undo, redo, block actions, table actions, AI. A notice shows under it. */
export function EditorBar({ editor, onAskAi }: EditorBarProps): React.JSX.Element {
  const [aiOpen, setAiOpen] = useState(false);
  const { notice, path } = editor;
  const off = editor.locked || editor.aiBusy;
  return (
    <div className="flex flex-col gap-2">
      <div className="flex justify-center">
        <Paper elevation={0} sx={{ display: "flex", alignItems: "center", gap: 0.5, p: 0.5, borderRadius: 1, boxShadow: 2 }}>
          <IconButton aria-label={B.undo} title={B.undo} disabled={!editor.canUndo} onClick={editor.undo}><Undo /></IconButton>
          <IconButton aria-label={B.redo} title={B.redo} disabled={!editor.canRedo} onClick={editor.redo}><Redo /></IconButton>
          <Divider orientation="vertical" flexItem />
          <IconButton aria-label={B.duplicate} title={B.duplicate} disabled={off || !path} onClick={editor.duplicate}><ContentCopy /></IconButton>
          <IconButton aria-label={B.delete} title={B.delete} disabled={off || !path} onClick={editor.remove}><DeleteOutline /></IconButton>
          <TableMenu editor={{ ...editor, kind: off ? null : editor.kind }} />
          <Divider orientation="vertical" flexItem />
          <Button startIcon={<AutoAwesome />} disabled={off || !editor.dom.html()} onClick={() => setAiOpen(true)}
            sx={{ borderRadius: 0.5, whiteSpace: "nowrap" }}>{B.askAi}</Button>
          <Button onClick={onAskAi} sx={{ borderRadius: 0.5, whiteSpace: "nowrap" }}>{B.assistant}</Button>
        </Paper>
      </div>
      {notice && <Alert severity="info" onClose={editor.dismissNotice}>{notice}</Alert>}
      <AiEditDialog open={aiOpen} scope={path ? "selection" : "slide"} onClose={() => setAiOpen(false)} onSubmit={editor.aiEdit} />
    </div>
  );
}
