import ArrowBack from "@mui/icons-material/ArrowBack";
import ChatBubbleOutlined from "@mui/icons-material/ChatBubbleOutlined";
import ChevronLeft from "@mui/icons-material/ChevronLeft";
import IconButton from "@mui/material/IconButton";
import Typography from "@mui/material/Typography";
import { Link as RouterLink } from "react-router-dom";

import { PhaseChip, projectTitle, type Project } from "@/features/projects";
import { PAGE_TEXTS } from "@/pages/texts";

interface ProjectHeaderProps {
  project: Project | undefined;
  /** True when the project cannot be opened. The header then shows a plain notice instead of a name. */
  failed: boolean;
  /** True while the assistant works. */
  working: boolean;
  /** True when the chat column is open on a wide screen. */
  chatOpen: boolean;
  /** Opens or folds the chat column. The button shows on a wide screen only: a narrow screen always shows the chat. */
  onToggleChat: () => void;
}

/** The way back, the name and the state of the project, and the chat toggle. It spans the whole page. */
export function ProjectHeader({ project, failed, working, chatOpen, onToggleChat }: ProjectHeaderProps): React.JSX.Element {
  const toggleLabel = chatOpen ? PAGE_TEXTS.collapseChat : PAGE_TEXTS.openChat;
  const name = project ? projectTitle(project) : failed ? PAGE_TEXTS.unknownProject : "";
  return (
    <div className="flex min-w-0 items-center gap-2 px-2 py-1">
      <IconButton component={RouterLink} to="/" size="small" aria-label={PAGE_TEXTS.backToDecks} title={PAGE_TEXTS.backToDecks}>
        <ArrowBack />
      </IconButton>
      <Typography variant="h3" component="h1" noWrap title={name} sx={{ minWidth: 0, flex: "0 1 auto" }}>{name}</Typography>
      {project ? <PhaseChip phase={project.phase} working={working} /> : null}
      <IconButton size="small" aria-label={toggleLabel} title={toggleLabel} aria-pressed={chatOpen} onClick={onToggleChat}
        sx={{ ml: "auto", display: { xs: "none", lg: "inline-flex" } }}>
        {chatOpen ? <ChevronLeft /> : <ChatBubbleOutlined />}
      </IconButton>
    </div>
  );
}
