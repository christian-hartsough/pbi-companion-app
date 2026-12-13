/** Shared workbench stage / project types (no behavior). */

export type StageId = "standards" | "model" | "code" | "history" | "canvas" | "health";
export type PoseId = "idle" | "casting" | "celebrating" | "busy";

export type OpenProject = {
  id: string;
  name: string;
  path?: string;
  source?: string;
  /** Desktop Analysis Services port when discovered live. */
  port?: string;
  /** MCP connection string when ListLocalInstances provided one. */
  connection_string?: string;
};

/** Workflow / menu order: Standards → Model → Code → History → Canvas → Health */
export const STAGES: StageId[] = ["standards", "model", "code", "history", "canvas", "health"];
export const STAGE_LABELS: Record<StageId, string> = {
  standards: "Standards",
  model: "Model",
  code: "Code",
  history: "History",
  canvas: "Canvas",
  health: "Health",
};

export type StandardsSectionId = "general" | "model" | "code" | "history" | "canvas" | "health";
export const STANDARDS_SECTIONS: StandardsSectionId[] = [
  "general",
  "model",
  "code",
  "history",
  "canvas",
  "health",
];
export const STANDARDS_SECTION_LABELS: Record<StandardsSectionId, string> = {
  general: "General",
  model: "Model",
  code: "Code",
  history: "History",
  canvas: "Canvas",
  health: "Health",
};
export const DEFAULT_STANDARDS_TEXT: Record<StandardsSectionId, string> = {
  general:
    "- Cite the standard you apply; warn or refuse when a request conflicts\n" +
    "- Prefer Contoso examples in demos — no real customer content\n",
  model:
    "- Measure names use PascalCase with spaces (e.g. Sales Amount)\n" +
    "- No bi-directional relationships unless documented\n",
  code:
    "- DAX measures include a description and format string\n" +
    "- Avoid CALCULATE with filter arguments that blank the table\n",
  history:
    "- Every applied change leaves a snapshot you can undo\n" +
    "- History entries name the stage and the rule that applied\n",
  canvas:
    "- Visual titles required on every canvas tile\n" +
    "- One primary message per page; avoid chart junk\n",
  health:
    "- Flag unused measures and orphaned relationships before ship\n" +
    "- Bloat findings stay actionable — name the object and the fix\n",
};

export const DOCK_MIN_PCT = 15;
export const DOCK_MAX_PCT = 75;
export const DOCK_DEFAULT_PCT = 28;

export const DEFAULT_SPLASH_MS = 5000;

/** Contoso demo stand-ins — only for `--demo` / offline UI (T-42 live mode never uses these). */
export const DEMO_OPEN_PROJECTS: OpenProject[] = [
  {
    id: "contoso-sales",
    name: "Contoso Sales",
    path: "C:\\Users\\Contoso\\Documents\\Contoso Sales.pbip",
    source: "demo",
  },
  {
    id: "throwaway-model",
    name: "Throwaway Model",
    path: "C:\\Users\\Contoso\\Documents\\Throwaway Model.pbip",
    source: "demo",
  },
];

export function isStage(value: string): value is StageId {
  return (STAGES as string[]).includes(value);
}

export function labelOf(id: StageId): string {
  return STAGE_LABELS[id] || id;
}
