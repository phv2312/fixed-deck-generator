import AttachFileIcon from "@mui/icons-material/AttachFile";
import SendIcon from "@mui/icons-material/Send";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import CircularProgress from "@mui/material/CircularProgress";
import IconButton from "@mui/material/IconButton";
import InputBase from "@mui/material/InputBase";
import { useRef, useState } from "react";

import { MENTION_LIST_ID, MentionList, mentionOptionId } from "@/features/chat/components/MentionList";
import { PictureStrip } from "@/features/chat/components/PictureStrip";
import { appendMention } from "@/features/chat/mentions";
import { useUploadPictures, useUploads } from "@/features/chat/queries";
import { CHAT_TEXTS } from "@/features/chat/texts";
import type { Upload } from "@/features/chat/types";
import { useMentionMenu, type Draft } from "@/features/chat/useMentionMenu";
import { errorText } from "@/shared/api";

interface ComposerProps {
  projectId: string;
  /** True while a turn runs. Sending and uploading stop; the field stays open for a draft. */
  busy: boolean;
  onSend: (message: string) => void;
  /** A warning above the field, for example why sending stops. */
  notice?: string | null;
  /** Shown in the toolbar under the field, before the send button. */
  meter?: React.ReactNode;
}

const MAX_ROWS = 5;
const ACCEPTED = "image/png,image/jpeg,image/webp";

function AttachButton({ disabled, onFiles }: { disabled: boolean; onFiles: (files: File[]) => void }): React.JSX.Element {
  const input = useRef<HTMLInputElement>(null);
  return (
    <>
      <input
        ref={input}
        type="file"
        accept={ACCEPTED}
        multiple
        hidden
        onChange={(event) => {
          onFiles([...(event.target.files ?? [])]);
          event.target.value = "";
        }}
      />
      <IconButton aria-label={CHAT_TEXTS.pictures.attach} title={CHAT_TEXTS.pictures.attach} disabled={disabled} onClick={() => input.current?.click()}>
        <AttachFileIcon />
      </IconButton>
    </>
  );
}

interface ToolbarProps {
  blocked: boolean;
  uploading: boolean;
  sendDisabled: boolean;
  meter?: React.ReactNode;
  onFiles: (files: File[]) => void;
}

/** The row under the field: attach on the left, the token meter and the send button on the right. */
function Toolbar({ blocked, uploading, sendDisabled, meter, onFiles }: ToolbarProps): React.JSX.Element {
  return (
    <div className="flex items-center gap-1 p-1">
      <AttachButton disabled={blocked} onFiles={onFiles} />
      {uploading ? <CircularProgress size="1.25rem" aria-label={CHAT_TEXTS.pictures.uploading} /> : null}
      <div className="ml-auto flex items-center gap-2">
        {meter}
        <IconButton
          type="submit"
          aria-label={CHAT_TEXTS.composer.send}
          title={`${CHAT_TEXTS.composer.send}. ${CHAT_TEXTS.composer.hint}`}
          disabled={sendDisabled}
          sx={{
            bgcolor: "primary.main",
            color: "primary.contrastText",
            borderRadius: 1.5,
            "&:hover": { bgcolor: "primary.dark" },
            "&.Mui-disabled": { bgcolor: "action.disabledBackground", color: "action.disabled" },
          }}
        >
          <SendIcon fontSize="small" />
        </IconButton>
      </div>
    </div>
  );
}

interface MessageFieldProps {
  field: React.RefObject<HTMLTextAreaElement | null>;
  draft: Draft;
  setDraft: React.Dispatch<React.SetStateAction<Draft>>;
  menu: ReturnType<typeof useMentionMenu>;
  /** The id of the mention that the menu highlights, or undefined. */
  chosenId: string | undefined;
  onSubmit: () => void;
}

/** The text area, without a frame. Enter sends, Shift and Enter add a line, and `@` opens the mention menu. */
function MessageField({ field, draft, setDraft, menu, chosenId, onSubmit }: MessageFieldProps): React.JSX.Element {
  return (
    <InputBase
      inputRef={field}
      placeholder={CHAT_TEXTS.composer.placeholder}
      value={draft.text}
      onChange={(event) => setDraft({ text: event.target.value, caret: event.target.selectionStart ?? event.target.value.length })}
      onSelect={(event) => {
        const { selectionStart } = event.target as HTMLTextAreaElement;
        setDraft((now) => ({ ...now, caret: selectionStart }));
      }}
      onKeyDown={(event) => {
        if (menu.onKeyDown(event)) return;
        if (event.key === "Enter" && !event.shiftKey) {
          event.preventDefault();
          onSubmit();
        }
      }}
      slotProps={{
        input: {
          "aria-label": CHAT_TEXTS.composer.label,
          "aria-controls": chosenId !== undefined ? MENTION_LIST_ID : undefined,
          "aria-activedescendant": chosenId !== undefined ? mentionOptionId(chosenId ?? "") : undefined,
        },
      }}
      multiline
      minRows={2}
      maxRows={MAX_ROWS}
      fullWidth
      sx={{ px: 1.5, pt: 1, pb: 0, minHeight: 0, alignItems: "flex-start" }}
    />
  );
}

interface NoticesProps {
  notice: string | null;
  /** The text of a failed upload, or null. */
  failure: string | null;
  onDismiss: () => void;
}

function Notices({ notice, failure, onDismiss }: NoticesProps): React.JSX.Element {
  return (
    <>
      {notice !== null ? <Alert severity="warning">{notice}</Alert> : null}
      {failure !== null ? <Alert severity="error" onClose={onDismiss}>{failure}</Alert> : null}
    </>
  );
}

/** The message field. Pictures come in by the attach button or by a drop, and `@` mentions one. */
export function Composer({ projectId, busy, onSend, notice = null, meter }: ComposerProps): React.JSX.Element {
  const [draft, setDraft] = useState<Draft>({ text: "", caret: 0 });
  const field = useRef<HTMLTextAreaElement>(null);
  const uploads = useUploads(projectId).data ?? [];
  const add = (upload: Upload): void =>
    setDraft(({ text }) => {
      const next = appendMention(text, upload.id);
      return { text: next, caret: next.length };
    });
  const attach = useUploadPictures(projectId, add);
  const menu = useMentionMenu(draft, uploads, (next) => {
    setDraft(next);
    requestAnimationFrame(() => field.current?.setSelectionRange(next.caret, next.caret));
  });
  const message = draft.text.trim();
  const blocked = busy || attach.isPending;
  const upload = (files: File[]): void => {
    if (!blocked && files.length > 0) attach.mutate(files);
  };

  const submit = (): void => {
    if (blocked || message === "") return;
    onSend(message);
    setDraft({ text: "", caret: 0 });
  };
  const chosen = menu.options[menu.active];

  return (
    <Box
      component="form"
      sx={{ display: "flex", flexDirection: "column", gap: 1, p: 1.5 }}
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
      onDragOver={(event) => event.preventDefault()}
      onDrop={(event) => {
        event.preventDefault();
        upload([...event.dataTransfer.files]);
      }}
    >
      <Notices notice={notice} failure={attach.isError ? errorText(attach.error) : null} onDismiss={() => attach.reset()} />
      <PictureStrip uploads={uploads} onMention={add} />
      <MentionList menu={menu} />
      <Box
        sx={{
          border: 1,
          borderColor: "divider",
          borderRadius: 2,
          bgcolor: "background.paper",
          transition: "border-color 120ms, box-shadow 120ms",
          "&:focus-within": { borderColor: "primary.main", boxShadow: (t) => `0 0 0 1px ${t.palette.primary.main}` },
        }}
      >
        <MessageField
          field={field}
          draft={draft}
          setDraft={setDraft}
          menu={menu}
          chosenId={chosen?.id}
          onSubmit={submit}
        />
        <Toolbar blocked={blocked} uploading={attach.isPending} sendDisabled={blocked || message === ""} meter={meter} onFiles={upload} />
      </Box>
    </Box>
  );
}
