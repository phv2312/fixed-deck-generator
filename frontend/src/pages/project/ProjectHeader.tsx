import ArrowBack from "@mui/icons-material/ArrowBack";
import Box from "@mui/material/Box";
import IconButton from "@mui/material/IconButton";
import Typography from "@mui/material/Typography";
import { Link as RouterLink } from "react-router-dom";

import { MemoryButton } from "@/features/memory";
import { ProgramButton } from "@/features/programs";
import { PhaseChip, projectTitle, type Project } from "@/features/projects";
import { QuestionBox } from "@/pages/project/QuestionBox";
import { PAGE_TEXTS } from "@/pages/texts";

interface ProjectHeaderProps {
  project: Project | undefined;
  /** True when the project cannot be opened. The header then shows a plain notice instead of a name. */
  failed: boolean;
  /** True while the assistant works. */
  working: boolean;
}

/** The way back, the name and the state of the project. It spans the whole page. */
export function ProjectHeader({ project, failed, working }: ProjectHeaderProps): React.JSX.Element {
  const name = project ? projectTitle(project) : failed ? PAGE_TEXTS.unknownProject : "";
  return (
    <div className="flex min-w-0 items-center gap-2 px-2 py-2">
      <IconButton component={RouterLink} to="/" size="small" aria-label={PAGE_TEXTS.backToDecks} title={PAGE_TEXTS.backToDecks}>
        <ArrowBack />
      </IconButton>
      <Typography variant="h3" component="h1" noWrap title={name} sx={{ minWidth: 0, flex: "0 1 auto" }}>{name}</Typography>
      {project ? (
        <Box sx={{ flex: "none", whiteSpace: "nowrap", px: 1.25, py: 0.5, border: 1, borderColor: "divider", borderRadius: 4, bgcolor: "background.default" }}>
          <PhaseChip phase={project.phase} working={working} />
        </Box>
      ) : null}
      {project ? <MemoryButton projectId={project.id} /> : null}
      {project ? (
        <ProgramButton projectId={project.id}
          question={(onAnswered) => <QuestionBox projectId={project.id} locked={working} poll onAnswered={onAnswered} />} />
      ) : null}
    </div>
  );
}
