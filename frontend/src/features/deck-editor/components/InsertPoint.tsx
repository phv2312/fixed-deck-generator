import Add from "@mui/icons-material/Add";
import Box from "@mui/material/Box";
import ButtonBase from "@mui/material/ButtonBase";

interface InsertPointProps {
  label: string;
  disabled: boolean;
  onClick: () => void;
}

const RULE = { content: '""', flex: 1, borderColor: "primary.main", borderStyle: "solid", borderWidth: 0,
  borderTopWidth: { md: 2 }, borderLeftWidth: { xs: 2, md: 0 } } as const;

/**
 * The gap between two thumbnails, which adds a slide at that place. It shows a line where the slide
 * goes on hover and on keyboard focus. A screen without hover shows it all the time.
 */
export function InsertPoint({ label, disabled, onClick }: InsertPointProps): React.JSX.Element {
  return (
    <ButtonBase
      aria-label={label}
      title={label}
      disabled={disabled}
      onClick={onClick}
      sx={(theme) => ({
        flex: "none", display: "flex", flexDirection: { xs: "column", md: "row" }, alignItems: "center",
        alignSelf: "stretch", width: { xs: theme.spacing(5.5), md: "auto" }, height: { md: theme.spacing(2.5) },
        // Take the place of the list gap, so the thumbnails stay close together.
        mx: { xs: -1, md: 0 }, my: { md: -1 }, pl: { md: 3 }, color: "primary.main",
        "&::before, &::after": RULE,
        transition: theme.transitions.create("opacity"),
        "@media (prefers-reduced-motion: reduce)": { transition: "none" },
        "@media (hover: hover)": { opacity: 0, "&:hover, &.Mui-focusVisible": { opacity: 1 } },
        // A finger needs a larger target, and a line that is always there must stay quiet.
        "@media (hover: none)": {
          height: { md: theme.spacing(5.5) }, color: "text.secondary",
          "&::before, &::after": { borderColor: "divider" },
          "& > span": { bgcolor: "background.paper", color: "text.secondary", border: 1, borderColor: "divider" },
        },
        "&.Mui-disabled": { visibility: "hidden" },
      })}
    >
      <Box component="span" sx={{ display: "flex", borderRadius: "50%", bgcolor: "primary.main", color: "primary.contrastText" }}>
        <Add fontSize="small" />
      </Box>
    </ButtonBase>
  );
}
