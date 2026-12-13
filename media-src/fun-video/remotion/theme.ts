import {loadFont as loadSans} from "@remotion/google-fonts/SourceSans3";
import {loadFont as loadMono} from "@remotion/google-fonts/IBMPlexMono";

const sans = loadSans("normal", {weights: ["400", "600", "700"], subsets: ["latin"]});
const mono = loadMono("normal", {weights: ["400", "600"], subsets: ["latin"]});

export const FPS = 30;
export const WIDTH = 1920;
export const HEIGHT = 1080;
export const sec = (s: number) => Math.round(s * FPS);

export const fontSans = sans.fontFamily;
export const fontMono = mono.fontFamily;

export const fonts = {
  body: fontSans,
  display: fontSans,
  mono: fontMono,
} as const;

/** Arcane tokens copied from interface/shared/tokens.css (dark). */
export const colors = {
  obsidian: "#0b121a",
  graphite: "#141c28",
  steel: "#1e2936",
  frost: "#e8eef5",
  cyan: "#33e6ff",
  teal: "#1aa6b8",
  accent: "#33e6ff",
  accentStrong: "#5aefff",
  accentSoft: "rgba(51, 230, 255, 0.12)",
  ink: "#e8eef5",
  inkMuted: "#8b9aab",
  canvas: "#0b121a",
  panel: "#141c28",
  panelElevated: "#17202c",
  hairline: "rgba(232, 238, 245, 0.1)",
  hairlineStrong: "rgba(232, 238, 245, 0.18)",
  warningInk: "#e0a84a",
  warningBg: "rgba(224, 168, 74, 0.12)",
  warningBorder: "rgba(224, 168, 74, 0.45)",
  success: "#3ecf8e",
  danger: "#e26b6b",
  onAccent: "#0b121a",
  shadow: "rgba(15, 27, 45, 0.45)",
  accentGlow: "rgba(51, 230, 255, 0.55)",
  accentMid: "rgba(51, 230, 255, 0.28)",
  scrim: "rgba(11, 18, 26, 0.55)",
} as const;

export const radius = {sm: 4, md: 6, lg: 10} as const;

export const stages = [
  "Standards",
  "Model",
  "Code",
  "History",
  "Canvas",
  "Health",
] as const;

export type StageName = (typeof stages)[number];

export const easing = {
  inout: [0.4, 0, 0.2, 1] as [number, number, number, number],
  out: [0.16, 1, 0.3, 1] as [number, number, number, number],
};

export const GITHUB = "https://github.com/christian-hartsough/pbi-companion-app";
export const GITHUB_SHORT = "github.com/christian-hartsough/pbi-companion-app";

export const sample = {
  file: "Contoso Sales.pbix",
  throwaway: "Throwaway.pbix",
  measure: "Sales Amount",
  formula: `Sales Amount =
DIVIDE (
    SUM ( FactSales[Sales] ),
    SUM ( FactSales[Qty] )
)`,
  tables: ["Fact Sales", "Dim Date", "Dim Product"],
  opener: "Rune online, staff charged. What can I help you transmute today?",
};
