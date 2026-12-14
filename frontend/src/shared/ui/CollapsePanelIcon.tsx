import SvgIcon, { type SvgIconProps } from "@mui/material/SvgIcon";

/** A window with a side panel on the left and a chevron that points left: "collapse the side panel". */
export function CollapsePanelIcon(props: SvgIconProps): React.JSX.Element {
  return (
    <SvgIcon {...props}>
      <g fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
        <rect x="3" y="3.5" width="18" height="17" rx="2.5" />
        <path d="M10 3.5v17" />
        <path d="M7.2 9.5 5.2 12l2 2.5" />
      </g>
    </SvgIcon>
  );
}
