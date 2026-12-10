import AttachFileIcon from "@mui/icons-material/AttachFile";
import SendIcon from "@mui/icons-material/Send";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import CircularProgress from "@mui/material/CircularProgress";
import IconButton from "@mui/material/IconButton";
import TextField from "@mui/material/TextField";
import { useRef, useState } from "react";

import { MENTION_LIST_ID, MentionList, mentionOptionId } from "@/features/chat/components/MentionList";
import { PictureStrip } from "@/features/chat/components/PictureStrip";
import { appendMention } from "@/features/chat/mentions";
import { useUploadPictures, useUploads } from "@/features/chat/queries";
import { CHAT_TEXTS } from "@/features/chat/texts";
import type { Upload } from "@/features/chat/types";
import { useMentionMenu, type Draft } from "@/features/chat/useMentionMenu";
import { errorText } from "@/shared/api";
import { useFocusRequest } from "@/shared/hooks";

interface ComposerProps {
  projectId: string;
  /** True while a turn runs. Sending and uploading stop; the field stays open for a draft. */
  busy: boolean;
  onSend: (message: string) => void;
  /** Each new value moves the focus to the field and scrolls it into view. Zero asks for nothing. */
  focusRequest: number;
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

/** The message field. Pictures come in by the attach button or by a drop, and `@` mentions one. */
export function Composer({ projectId, busy, onSend, focusRequest }: ComposerProps): React.JSX.Element {
  const [draft, setDraft] = useState<Draft>({ text: "", caret: 0 });
  const field = useRef<HTMLTextAreaElement>(null);
  useFocusRequest(field, focusRequest);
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
      sx={{ display: "flex", flexDirection: "column", gap: 1, p: 1.5, borderTop: 1, borderColor: "divider" }}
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
      {attach.isError ? <Alert severity="error" onClose={() => attach.reset()}>{errorText(attach.error)}</Alert> : null}
      <PictureStrip uploads={uploads} onMention={add} />
      <MentionList menu={menu} />
      <div className="flex items-start gap-2">
        <AttachButton disabled={blocked} onFiles={upload} />
        <TextField
          inputRef={field}
          label={CHAT_TEXTS.composer.label}
          placeholder={CHAT_TEXTS.composer.placeholder}
          helperText={attach.isPending ? CHAT_TEXTS.pictures.uploading : CHAT_TEXTS.composer.hint}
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
              submit();
            }
          }}
          slotProps={{ htmlInput: { "aria-controls": chosen ? MENTION_LIST_ID : undefined, "aria-activedescendant": chosen ? mentionOptionId(chosen.id) : undefined } }}
          multiline
          maxRows={MAX_ROWS}
          size="small"
          fullWidth
        />
        {attach.isPending ? <CircularProgress size="1.5rem" aria-label={CHAT_TEXTS.pictures.uploading} /> : null}
        <IconButton type="submit" color="primary" aria-label={CHAT_TEXTS.composer.send} disabled={blocked || message === ""}>
          <SendIcon />
        </IconButton>
      </div>
    </Box>
  );
}
