import {sec} from "./theme";

export type BeatId =
  | "hook"
  | "problem"
  | "solution"
  | "overview"
  | "coreAsk"
  | "coreCode"
  | "payoff"
  | "diff"
  | "benefits"
  | "setup"
  | "outro";

export type Beat = {
  id: BeatId;
  startSec: number;
  durationSec: number;
  caption: string;
  purpose: string;
  kind: "marketing" | "product";
  activeItem?: "Standards" | "Model" | "Code" | "History" | "Canvas" | "Health";
};

/** Picture clock. Source of truth. VO must end ≥ 0.3 s before each beat's end. */
export const BEATS: Beat[] = [
  {
    id: "hook",
    startSec: 0,
    durationSec: 7.2,
    caption: "AI beside Desktop. You stay in charge.",
    purpose: "What it is, no chrome.",
    kind: "marketing",
  },
  {
    id: "problem",
    startSec: 7.2,
    durationSec: 7.5,
    caption: "One bad measure wrecks the page.",
    purpose: "The scary live-report question.",
    kind: "marketing",
  },
  {
    id: "solution",
    startSec: 14.7,
    durationSec: 5.5,
    caption: "Shows it. Asks. Can undo.",
    purpose: "Three chips: show, ask, undo.",
    kind: "marketing",
  },
  {
    id: "overview",
    startSec: 20.2,
    durationSec: 7.5,
    caption: "Workbench, not a chat tab.",
    purpose: "Real chrome appears.",
    kind: "product",
    activeItem: "Code",
  },
  {
    id: "coreAsk",
    startSec: 27.7,
    durationSec: 11,
    caption: "Nothing writes until Approve.",
    purpose: "Approval card on a Contoso measure.",
    kind: "product",
    activeItem: "Code",
  },
  {
    id: "coreCode",
    startSec: 38.7,
    durationSec: 11,
    caption: "Rune drafts. You keep the pen.",
    purpose: "Code formula + Contoso model map.",
    kind: "product",
    activeItem: "Code",
  },
  {
    id: "payoff",
    startSec: 49.7,
    durationSec: 14,
    caption: "Change log. Undo on a throwaway.",
    purpose: "History depth + honest undo.",
    kind: "product",
    activeItem: "History",
  },
  {
    id: "diff",
    startSec: 63.7,
    durationSec: 6.5,
    caption: "Working demo. No fake awards.",
    purpose: "Honest constraint.",
    kind: "marketing",
  },
  {
    id: "benefits",
    startSec: 70.2,
    durationSec: 7.5,
    caption: "Ask first. Show work. Walk it back.",
    purpose: "Three benefit rows.",
    kind: "marketing",
  },
  {
    id: "setup",
    startSec: 77.7,
    durationSec: 6.5,
    caption: "Pick the open file. Launch.",
    purpose: "Greeting path, no fake commands.",
    kind: "product",
    activeItem: "Standards",
  },
  {
    id: "outro",
    startSec: 84.2,
    durationSec: 7.8,
    caption: "github.com/christian-hartsough/pbi-companion-app",
    purpose: "CTA is the repo URL only.",
    kind: "marketing",
  },
];

export const TOTAL_SEC = BEATS.reduce((n, b) => n + b.durationSec, 0);
export const TOTAL_FRAMES = sec(TOTAL_SEC);

export const SHORT_IDS: BeatId[] = ["hook", "solution", "coreAsk", "outro"];

export const shortBeats = (): Beat[] => {
  let t = 0;
  return SHORT_IDS.map((id) => {
    const src = BEATS.find((b) => b.id === id)!;
    const beat = {...src, startSec: t};
    t += src.durationSec;
    return beat;
  });
};

export const SHORT_TOTAL_SEC = SHORT_IDS.reduce((n, id) => n + BEATS.find((b) => b.id === id)!.durationSec, 0);
export const SHORT_TOTAL_FRAMES = sec(SHORT_TOTAL_SEC);
