import Box from "@mui/material/Box";
import { useState } from "react";
import { useParams } from "react-router-dom";

import { isProjectNotFound, useProject } from "@/features/projects";
import { ChatSidebar } from "@/pages/project/ChatSidebar";
import { ProjectHeader } from "@/pages/project/ProjectHeader";
import { ProjectPane } from "@/pages/project/ProjectPane";
import { useProjectTurn } from "@/pages/project/useProjectTurn";
import { PAGE_TEXTS } from "@/pages/texts";
import { ErrorState, LoadingState } from "@/shared/ui";

export function ProjectPage(): React.JSX.Element {
  const { projectId = "" } = useParams();
  const project = useProject(projectId);
  const turn = useProjectTurn(projectId);
  const [chatOpen, setChatOpen] = useState(true);
  const [chatFocus, setChatFocus] = useState(0);
  // Open the chat and put the focus in its field, so the user sees where to write.
  const openChat = (): void => {
    setChatOpen(true);
    setChatFocus((count) => count + 1);
  };
  const retry = isProjectNotFound(project.error) ? undefined : () => void project.refetch();

  return (
    <div className="flex min-h-dvh flex-col lg:h-dvh">
      <Box sx={{ borderBottom: 1, borderColor: "divider" }}>
        <ProjectHeader project={project.data} failed={project.isError} working={turn.busy}
          chatOpen={chatOpen} onToggleChat={() => setChatOpen(!chatOpen)} />
      </Box>
      {/* The workspace comes first in the document, so Tab follows the screen order on a narrow screen. */}
      <div className={`grid min-h-0 flex-1 grid-cols-1 ${chatOpen ? "lg:grid-cols-[24rem_1fr]" : "lg:grid-cols-[1fr]"} lg:grid-rows-[minmax(0,1fr)]`}>
        <main aria-label={PAGE_TEXTS.rightPane} className={`min-h-0 overflow-y-auto p-6 ${chatOpen ? "lg:col-start-2" : "lg:col-start-1"} lg:row-start-1 lg:p-8`}>
          {project.isPending ? <LoadingState /> : null}
          {project.isError ? <ErrorState error={project.error} onRetry={retry} /> : null}
          {project.data ? <ProjectPane project={project.data} turn={turn} onOpenChat={openChat} /> : null}
        </main>
        <ChatSidebar projectId={projectId} turn={turn} unavailable={project.isError} open={chatOpen} focusRequest={chatFocus} />
      </div>
    </div>
  );
}
