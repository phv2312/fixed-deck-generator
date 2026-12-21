import Alert from "@mui/material/Alert";
import Link from "@mui/material/Link";

import { publishedPageUrl } from "@/features/publish/api";
import { usePublication } from "@/features/publish/queries";
import { PUBLISH_TEXTS } from "@/features/publish/texts";

/** The last publication, with its page to open or to download. */
export function PublicationNotice({ projectId, revision }: { projectId: string; revision: number | undefined }): React.JSX.Element | null {
  const { data } = usePublication(projectId);
  if (!data) return null;
  const outdated = revision !== undefined && revision !== data.revision;
  return (
    <Alert severity={outdated ? "info" : "success"}>
      {PUBLISH_TEXTS.published(data.published_at)} {outdated ? `${PUBLISH_TEXTS.outdated} ` : null}
      <Link href={publishedPageUrl(projectId, false)} target="_blank" rel="noopener">{PUBLISH_TEXTS.view}</Link>
      {" · "}
      <Link href={publishedPageUrl(projectId, true)}>{PUBLISH_TEXTS.download}</Link>
    </Alert>
  );
}
