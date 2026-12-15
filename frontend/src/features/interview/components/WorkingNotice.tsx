import Box from "@mui/material/Box";

import { INTERVIEW_TEXTS } from "@/features/interview/texts";

const TYPING_DOTS = [68, 80, 92];
const DOT_DELAY_SECONDS = 0.2;
const LOOP = { transformBox: "fill-box", transformOrigin: "center" } as const;

/** Each part loops on its own: the robot bobs, the antenna pulses, the eyes blink, the dots type. */
const ROBOT_SX = {
  width: "14rem",
  height: "14rem",
  color: "text.primary",
  "& .face": { fill: (theme: { palette: { background: { paper: string } } }) => theme.palette.background.paper },
  "& .accent": { fill: (theme: { palette: { primary: { main: string } } }) => theme.palette.primary.main },
  "& .robot": { ...LOOP, animation: "robot-bob 2.4s ease-in-out infinite" },
  "& .antenna": { ...LOOP, animation: "robot-pulse 1.2s ease-in-out infinite" },
  "& .eye": { ...LOOP, animation: "robot-blink 4s ease-in-out infinite" },
  "& .dot": { ...LOOP, animation: "robot-type 1.2s ease-in-out infinite" },
  "@keyframes robot-bob": { "0%, 100%": { transform: "translateY(0)" }, "50%": { transform: "translateY(-6px)" } },
  "@keyframes robot-pulse": { "0%, 100%": { opacity: 1, transform: "scale(1)" }, "50%": { opacity: 0.4, transform: "scale(1.35)" } },
  "@keyframes robot-blink": { "0%, 92%, 100%": { transform: "scaleY(1)" }, "96%": { transform: "scaleY(0.1)" } },
  "@keyframes robot-type": { "0%, 60%, 100%": { opacity: 0.35, transform: "translateY(0)" }, "30%": { opacity: 1, transform: "translateY(-4px)" } },
  "@media (prefers-reduced-motion: reduce)": { "& *": { animation: "none" } },
};

/** Shown while the assistant works and there is no question or plan to show yet. The chat already says it in words. */
export function WorkingNotice(): React.JSX.Element {
  return (
    <div role="status" className="flex min-h-full items-center justify-center">
      <Box component="svg" viewBox="0 0 160 160" role="img" aria-label={INTERVIEW_TEXTS.working.title} sx={ROBOT_SX}>
        <g className="robot">
          <line x1="80" y1="38" x2="80" y2="26" stroke="currentColor" strokeWidth="4" strokeLinecap="round" />
          <circle className="antenna accent" cx="80" cy="20" r="6" />
          <rect x="24" y="62" width="12" height="26" rx="5" fill="currentColor" />
          <rect x="124" y="62" width="12" height="26" rx="5" fill="currentColor" />
          <rect className="face" x="36" y="38" width="88" height="70" rx="20" stroke="currentColor" strokeWidth="4" />
          <ellipse className="eye accent" cx="62" cy="66" rx="7" ry="9" />
          <ellipse className="eye accent" cx="98" cy="66" rx="7" ry="9" />
          {TYPING_DOTS.map((x, index) => (
            <circle key={x} className="dot accent" cx={x} cy="92" r="5" style={{ animationDelay: `${index * DOT_DELAY_SECONDS}s` }} />
          ))}
          <rect x="52" y="116" width="56" height="28" rx="10" fill="currentColor" />
        </g>
      </Box>
    </div>
  );
}
