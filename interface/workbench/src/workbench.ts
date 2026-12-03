// Workbench shell: launch entry → Rune band + stages + takeover (ADR-0006 IIFE).
// Launch: splash only if load ≥ threshold; then Rune greeting + open projects →
// Launch session opens full-size Rune takeover with persona opener (docs/rune-persona.md).

import { SESSION_OPENER } from "./session-opener.generated";
import {
  DEMO_HISTORY_CHANGES,
  buildExpressionDiff,
  changesForObject,
  filterChanges,
  findChange,
  formatHistoryShortDate,
  formatHistoryTime,
  getActiveHistoryFileKey,
  getLedgerChanges,
  groupChangesByDay,
  isShowingHistorySeed,
  kindGlyph,
  loadHistoryForFile,
  onHistoryLedgerChange,
  persistHistoryLedger,
  recordHistoryBatch,
  recordHistoryChange,
  setHistoryPersistBridge,
  statusLabel,
  versionsForObject,
  type HistoryChange,
  type HistoryRecordInput,
  type SourceFilter,
} from "./history-ledger";
import {
  loadCanvasForFile,
  setCanvasPersistBridge,
  wireCanvasStage,
} from "./canvas-stage";
import { validateDesignSpec, type DesignSpec, type DesignVersion } from "./design-spec";
import {
  MAINTENANCE_PLAN_PROMPT,
  refreshModelHealthDashboard,
  setModelHealthAskRuneHandler,
  wireModelHealthExports,
  type HealthTabId,
} from "./model-health";
import {
  applyPermissionPatch,
  demoWriteBlockedMessage,
  demoWritesAllowed,
  formulaToolWrites,
  historyObjectKeyForCalc,
  type RunePermissions,
} from "./rune-permissions";

type StageId = "standards" | "model" | "code" | "history" | "canvas" | "health";
type PoseId = "idle" | "casting" | "celebrating" | "busy";

type OpenProject = {
  id: string;
  name: string;
  path?: string;
  source?: string;
};

/** Workflow / menu order: Standards → Model → Code → History → Canvas → Health */
const STAGES: StageId[] = ["standards", "model", "code", "history", "canvas", "health"];
const STAGE_LABELS: Record<StageId, string> = {
  standards: "Standards",
  model: "Model",
  code: "Code",
  history: "History",
  canvas: "Canvas",
  health: "Health",
};

type StandardsSectionId = "general" | "model" | "code" | "history" | "canvas" | "health";
const STANDARDS_SECTIONS: StandardsSectionId[] = [
  "general",
  "model",
  "code",
  "history",
  "canvas",
  "health",
];
const STANDARDS_SECTION_LABELS: Record<StandardsSectionId, string> = {
  general: "General",
  model: "Model",
  code: "Code",
  history: "History",
  canvas: "Canvas",
  health: "Health",
};
const DEFAULT_STANDARDS_TEXT: Record<StandardsSectionId, string> = {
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

const DOCK_MIN_PCT = 15;
const DOCK_MAX_PCT = 75;
const DOCK_DEFAULT_PCT = 28;

type ModelTableId = "fact-sales" | "dim-date" | "dim-product";
type ModelLayoutId = "star" | "left-right" | "top-bottom";
type ModelFieldKind = "key" | "column" | "measure";
type ModelField = { name: string; kind: ModelFieldKind };
type ModelTableInfo = {
  id: ModelTableId;
  label: string;
  kind: "Fact" | "Dim";
  fields: ModelField[];
};

/** Contoso demo tables — field lists intentionally exceed 8 so the node dropdown scrolls. */
const MODEL_TABLES: ModelTableInfo[] = [
  {
    id: "fact-sales",
    label: "Fact Sales",
    kind: "Fact",
    fields: [
      { name: "DateKey", kind: "key" },
      { name: "ProductKey", kind: "key" },
      { name: "CustomerKey", kind: "key" },
      { name: "StoreKey", kind: "key" },
      { name: "Amount", kind: "column" },
      { name: "Quantity", kind: "column" },
      { name: "UnitPrice", kind: "column" },
      { name: "DiscountAmount", kind: "column" },
      { name: "SalesOrderLine", kind: "column" },
      { name: "PromotionKey", kind: "key" },
      { name: "Sales Amount", kind: "measure" },
    ],
  },
  {
    id: "dim-date",
    label: "Dim Date",
    kind: "Dim",
    fields: [
      { name: "DateKey", kind: "key" },
      { name: "Date", kind: "column" },
      { name: "Year", kind: "column" },
      { name: "Quarter", kind: "column" },
      { name: "Month", kind: "column" },
      { name: "MonthName", kind: "column" },
      { name: "Week", kind: "column" },
      { name: "DayOfWeek", kind: "column" },
      { name: "IsHoliday", kind: "column" },
      { name: "FiscalYear", kind: "column" },
    ],
  },
  {
    id: "dim-product",
    label: "Dim Product",
    kind: "Dim",
    fields: [
      { name: "ProductKey", kind: "key" },
      { name: "Product Name", kind: "column" },
      { name: "Category", kind: "column" },
      { name: "Subcategory", kind: "column" },
      { name: "Color", kind: "column" },
      { name: "Size", kind: "column" },
      { name: "Brand", kind: "column" },
      { name: "ListPrice", kind: "column" },
      { name: "StandardCost", kind: "column" },
      { name: "ProductSKU", kind: "column" },
    ],
  },
];
/** Visible rows in an open node field list before scrolling. */
const MODEL_FIELD_VISIBLE = 8;
type ModelEdgeId = "sales-date" | "sales-product";
type ModelEdgeInfo = {
  id: ModelEdgeId;
  from: ModelTableId;
  to: ModelTableId;
  fromColumn: string;
  toColumn: string;
  cardinality: string;
  active: boolean;
  crossFilter: string;
};
const MODEL_EDGES: ModelEdgeInfo[] = [
  {
    id: "sales-date",
    from: "fact-sales",
    to: "dim-date",
    fromColumn: "DateKey",
    toColumn: "DateKey",
    cardinality: "Many to one (*:1)",
    active: true,
    crossFilter: "Single",
  },
  {
    id: "sales-product",
    from: "fact-sales",
    to: "dim-product",
    fromColumn: "ProductKey",
    toColumn: "ProductKey",
    cardinality: "Many to one (*:1)",
    active: true,
    crossFilter: "Single",
  },
];
type ModelFieldRef = { table: ModelTableId; field: string };
type ModelRelDraft = {
  from: ModelFieldRef;
  to: ModelFieldRef;
  evaluation: string;
};
const MODEL_LAYOUTS: Record<ModelLayoutId, Record<ModelTableId, { x: number; y: number }>> = {
  star: {
    "fact-sales": { x: 50, y: 52 },
    "dim-date": { x: 22, y: 28 },
    "dim-product": { x: 78, y: 28 },
  },
  "left-right": {
    "dim-date": { x: 18, y: 48 },
    "fact-sales": { x: 50, y: 48 },
    "dim-product": { x: 82, y: 48 },
  },
  "top-bottom": {
    "dim-date": { x: 50, y: 18 },
    "fact-sales": { x: 50, y: 48 },
    "dim-product": { x: 50, y: 78 },
  },
};
/** Show the hover splash only when readiness takes at least this long. */
const DEFAULT_SPLASH_MS = 5000;

/** Contoso demo stand-ins until Desktop open-project discovery is wired. */
const DEMO_OPEN_PROJECTS: OpenProject[] = [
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

const $ = (id: string) => document.getElementById(id);

function isStage(value: string): value is StageId {
  return (STAGES as string[]).includes(value);
}

function labelOf(id: StageId): string {
  return STAGE_LABELS[id] || id;
}

let current: StageId = "standards";
let lastStageBeforeTakeover: StageId = "standards";
let takeover = false;
let switching = false;
let pendingPropose: StageId | null = null;
let reduceMotion = false;

let sessionActive = false;
let loadReady = false;
/** When true, shell/configure owns readiness — offline auto-ready must not steal it. */
let configureOwnsReady = false;
let splashVisible = false;
let splashTimer: number | null = null;
let splashThresholdMs = DEFAULT_SPLASH_MS;
let selectedProjectId: string | null = null;
let openProjects: OpenProject[] = DEMO_OPEN_PROJECTS.slice();
let discoverySource: "demo" | "bridge" | "config" = "demo";
/** Shell --demo / no live chatBridge — local replies complete the UI. */
let demoMode = true;
let dockWidthPct = DOCK_DEFAULT_PCT;
/** Dock collapsed to a floating Rune on the left edge. */
let dockMinimized = false;
/** Expand takeover has begun a chat (hides empty hero thread state). */
let takeoverChatting = false;
let thinkingTimer: number | null = null;
let thinkingRotateTimer: number | null = null;
let thinkingTimeout: number | null = null;
let thinkingToken = 0;
const THINKING_MESSAGES = [
  "Consulting the Contoso star schema…",
  "Tracing relationships…",
  "Checking filter context…",
  "Sharpening the crystal…",
  "Weighing Standards…",
  "Almost there…",
];
const THINKING_TIMEOUT_MS = 18000;

const TAKEOVER_STARTERS: { id: string; label: string; prompt: string; stage?: StageId }[] = [
  { id: "app-tour", label: "App tour", prompt: "App tour" },
  { id: "workshop-calc", label: "Workshop a calc", prompt: "Workshop a calc", stage: "code" },
  { id: "review-model", label: "Review data model", prompt: "Review data model", stage: "model" },
  { id: "health-check", label: "Health Check", prompt: "Health Check", stage: "health" },
];
/** Demo permission toggles — Full data access off by default blocks DAX query / Trace avenues. */
const runePermissions: RunePermissions = {
  readOnly: true,
  autoApprove: false,
  fullDataAccess: false,
};
const FULL_DATA_REQUIRED_MSG = "Full data access required";
let standardsSection: StandardsSectionId = "general";
const standardsDrafts: Record<StandardsSectionId, string> = {
  general: DEFAULT_STANDARDS_TEXT.general,
  model: DEFAULT_STANDARDS_TEXT.model,
  code: DEFAULT_STANDARDS_TEXT.code,
  history: DEFAULT_STANDARDS_TEXT.history,
  canvas: DEFAULT_STANDARDS_TEXT.canvas,
  health: DEFAULT_STANDARDS_TEXT.health,
};
let selectedModelTable: ModelTableId | null = "fact-sales";
let selectedModelEdge: ModelEdgeId | null = null;
let modelLayout: ModelLayoutId = "star";

try {
  reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
} catch {
  reduceMotion = false;
}

function setPose(pose: PoseId) {
  const node = $("rune-expression");
  if (!node) return;
  node.setAttribute("data-pose", pose);
  node.setAttribute("title", pose.charAt(0).toUpperCase() + pose.slice(1));
}

function setStatus(text: string) {
  const status = $("status");
  if (status) status.textContent = text;
}

function navButtons(): NodeListOf<HTMLButtonElement> {
  return document.querySelectorAll<HTMLButtonElement>(".stage-nav [data-stage]");
}

function stageEl(id: StageId): HTMLElement | null {
  return document.getElementById("stage-" + id);
}

/** Pass null while Expand/takeover owns the view — no stage should read as current. */
function applyNav(id: StageId | null) {
  navButtons().forEach((btn) => {
    const stage = btn.getAttribute("data-stage");
    if (id && stage === id) btn.setAttribute("aria-current", "page");
    else btn.removeAttribute("aria-current");
  });
}

function switchStage(id: StageId, opts?: { force?: boolean }): boolean {
  if (!isStage(id)) return false;
  if (switching) return false;
  // Clicking a stage while expanded minimizes and lands on that stage.
  if (takeover) {
    lastStageBeforeTakeover = id;
    exitTakeover();
    if (id === current && !opts?.force) return true;
  }
  if (id === current && !opts?.force) return true;
  switching = true;
  const from = stageEl(current);
  const to = stageEl(id);
  if (!to) {
    switching = false;
    return false;
  }

  hidePropose();
  pendingPropose = null;

  if (from && from !== to) {
    from.classList.remove("is-active");
    from.setAttribute("hidden", "");
  }
  to.removeAttribute("hidden");
  to.classList.add("is-active");
  applyNav(id);
  current = id;
  lastStageBeforeTakeover = id;
  setStatus("Stage: " + labelOf(id));
  if (id !== "health") syncHealthChatSuggestions(false);
  switching = false;
  document.dispatchEvent(new CustomEvent("rune:stage", { detail: { stage: id } }));
  return true;
}

function hidePropose() {
  const toast = $("propose-toast");
  if (toast) toast.classList.remove("is-visible");
}

function proposeStage(id: StageId, reason?: string): boolean {
  if (!isStage(id) || id === current) return false;
  pendingPropose = id;
  const text = $("propose-text");
  if (text) {
    text.textContent =
      "Rune suggests " + labelOf(id) +
      (reason ? " — " + String(reason).slice(0, 120) : "") + ".";
  }
  const toast = $("propose-toast");
  if (toast) toast.classList.add("is-visible");
  setPose("casting");
  document.dispatchEvent(new CustomEvent("rune:propose-stage", { detail: { stage: id, reason: reason || null } }));
  return true;
}

function sessionOpenerFor(project: OpenProject | null): string {
  const base = SESSION_OPENER;
  if (!project) return base;
  return base + " (" + project.name + " is open.)";
}

function syncExpandControl() {
  const expand = $("rune-expand") as HTMLButtonElement | null;
  if (expand) {
    // Expand stays visible in takeover as “restore left dock” (not floating minimize).
    expand.hidden = dockMinimized;
    expand.setAttribute("aria-pressed", takeover ? "true" : "false");
    if (takeover) {
      expand.title = "Restore left dock";
      expand.setAttribute("aria-label", "Restore left dock");
    } else {
      expand.title = "Expand chat";
      expand.setAttribute("aria-label", "Expand chat");
    }
    const expandIcon = expand.querySelector(".icon-expand") as HTMLElement | null;
    const restoreIcon = expand.querySelector(".icon-restore-dock") as HTMLElement | null;
    if (expandIcon) expandIcon.hidden = !!takeover;
    if (restoreIcon) restoreIcon.hidden = !takeover;
  }
  const minimize = $("rune-minimize") as HTMLButtonElement | null;
  if (minimize) {
    minimize.hidden = dockMinimized;
    minimize.title = "Minimize chat to the left edge";
    minimize.setAttribute("aria-label", "Minimize chat to the left edge");
  }
  const newChat = $("new-chat");
  if (newChat) newChat.hidden = !takeover || dockMinimized;
  const edge = $("rune-edge") as HTMLButtonElement | null;
  if (edge) edge.hidden = !dockMinimized;
  const hero = $("takeover-hero");
  if (hero) hero.hidden = !takeover || dockMinimized;
  document.body.classList.toggle("rune-dock-minimized", dockMinimized);
  document.body.classList.toggle("rune-takeover-chatting", takeover && takeoverChatting);
  const tag = $("takeover-tagline");
  if (tag) {
    const project = openProjects.find((p) => p.id === selectedProjectId) || null;
    tag.textContent = project
      ? "What should we transmute in " + project.name + "?"
      : "What should we transmute first?";
  }
}

function closeDockMenus() {
  for (const id of ["permissions-menu", "skills-menu"] as const) {
    const menu = $(id);
    if (menu) menu.hidden = true;
  }
  const permBtn = $("rune-permissions");
  const skillsBtn = $("rune-skills");
  if (permBtn) permBtn.setAttribute("aria-expanded", "false");
  if (skillsBtn) skillsBtn.setAttribute("aria-expanded", "false");
}

function toggleDockMenu(menuId: "permissions-menu" | "skills-menu", buttonId: string) {
  const menu = $(menuId);
  const btn = $(buttonId);
  if (!menu || !btn) return;
  const willOpen = menu.hidden;
  closeDockMenus();
  if (willOpen) {
    menu.hidden = false;
    btn.setAttribute("aria-expanded", "true");
  }
}

function syncPermissionControls() {
  const readOnly = $("perm-read-only") as HTMLInputElement | null;
  const autoApprove = $("perm-auto-approve") as HTMLInputElement | null;
  const fullData = $("perm-full-data") as HTMLInputElement | null;
  if (readOnly) readOnly.checked = runePermissions.readOnly;
  if (autoApprove) autoApprove.checked = runePermissions.autoApprove;
  if (fullData) fullData.checked = runePermissions.fullDataAccess;
  for (const [id, on] of [
    ["perm-read-only", runePermissions.readOnly],
    ["perm-auto-approve", runePermissions.autoApprove],
    ["perm-full-data", runePermissions.fullDataAccess],
  ] as const) {
    const label = $(id)?.closest(".dock-menu-item");
    if (label) label.setAttribute("aria-checked", on ? "true" : "false");
  }
  const applyBtn = $("code-apply") as HTMLButtonElement | null;
  if (applyBtn) {
    applyBtn.disabled = runePermissions.readOnly;
    applyBtn.title = runePermissions.readOnly
      ? demoWriteBlockedMessage("Apply")
      : "Apply formula";
  }
  const relApply = $("model-rel-apply") as HTMLButtonElement | null;
  if (relApply) {
    relApply.disabled = runePermissions.readOnly;
    relApply.title = runePermissions.readOnly
      ? demoWriteBlockedMessage("apply relationships")
      : "Apply relationship";
  }
  renderCurrentResult();
}

function getRunePermissions() {
  return { ...runePermissions };
}

function setRunePermissions(partial: Partial<RunePermissions>) {
  const next = applyPermissionPatch(runePermissions, partial);
  runePermissions.readOnly = next.readOnly;
  runePermissions.autoApprove = next.autoApprove;
  runePermissions.fullDataAccess = next.fullDataAccess;
  syncPermissionControls();
  return getRunePermissions();
}

/** Gate demo Apply / schema / history-recording paths when Read only is on. */
function assertDemoWrite(action: string, opts?: { chat?: boolean }): boolean {
  if (demoWritesAllowed(runePermissions)) return true;
  const msg = demoWriteBlockedMessage(action);
  setStatus(msg);
  if (opts?.chat !== false) appendBubble("assistant", msg + ".");
  return false;
}

function minimizeDock() {
  if (dockMinimized) return;
  if (takeover) exitTakeover();
  closeDockMenus();
  dockMinimized = true;
  syncExpandControl();
  setStatus("Rune minimized — click him to restore");
  setPose("idle");
  document.dispatchEvent(new CustomEvent("rune:dock-minimized", { detail: { minimized: true } }));
}

function restoreDock() {
  if (!dockMinimized) return;
  dockMinimized = false;
  syncExpandControl();
  applyDockWidth(dockWidthPct);
  setStatus("Chat with Rune");
  setPose("idle");
  ($("input") as HTMLInputElement | HTMLTextAreaElement | null)?.focus();
  document.dispatchEvent(new CustomEvent("rune:dock-minimized", { detail: { minimized: false } }));
}

function threadHasMessages(): boolean {
  const log = $("log");
  return !!(log && log.querySelector(".bubble"));
}

function enterTakeover() {
  if (takeover) return;
  if (dockMinimized) restoreDock();
  lastStageBeforeTakeover = current;
  takeover = true;
  // Keep the existing thread visible when Expand opens over a conversation.
  takeoverChatting = threadHasMessages();
  document.body.classList.add("rune-takeover-active");
  // Full-screen chat owns the view — clear stage highlight (do not leave Standards lit).
  applyNav(null);
  applyDockWidth(dockWidthPct);
  syncExpandControl();
  setStatus("Chat with Rune");
  setPose("idle");
  ($("input") as HTMLInputElement | HTMLTextAreaElement | null)?.focus();
  document.dispatchEvent(new CustomEvent("rune:takeover", { detail: { active: true } }));
}

function refreshModelAfterLayout() {
  if (current !== "model") return;
  window.requestAnimationFrame(() => {
    drawModelEdges();
    fitModelCamera();
    updateModelMinimap();
  });
}

function exitTakeover() {
  if (!takeover) return;
  takeover = false;
  document.body.classList.remove("rune-takeover-active");
  document.body.classList.remove("rune-takeover-chatting");
  const log = $("log");
  if (log && !log.querySelector(".bubble")) {
    const project = openProjects.find((p) => p.id === selectedProjectId) || null;
    appendBubble("assistant", sessionOpenerFor(project), { actions: true });
  }
  applyDockWidth(dockWidthPct);
  syncExpandControl();
  const resume = lastStageBeforeTakeover;
  applyNav(resume);
  setStatus("Stage: " + labelOf(resume));
  // Takeover hid `.stage-host` (display:none); Model edges/camera need a post-show refit.
  refreshModelAfterLayout();
  document.dispatchEvent(new CustomEvent("rune:takeover", { detail: { active: false, stage: resume } }));
}

const THEME_STORAGE_KEY = "rune.theme";

function applyTheme(theme: "dark" | "light") {
  document.documentElement.setAttribute("data-theme", theme);
  const dark = $("theme-dark") as HTMLInputElement | null;
  const light = $("theme-light") as HTMLInputElement | null;
  if (dark) dark.checked = theme === "dark";
  if (light) light.checked = theme === "light";
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    /* ignore */
  }
}

function loadStoredTheme(): "dark" | "light" {
  try {
    const raw = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (raw === "light" || raw === "dark") return raw;
  } catch {
    /* ignore */
  }
  return "dark";
}

function openSettings() {
  const backdrop = $("settings-backdrop");
  if (backdrop) backdrop.classList.add("is-open");
}

function closeSettings() {
  const backdrop = $("settings-backdrop");
  if (backdrop) backdrop.classList.remove("is-open");
}

const CHAT_ACTION_CARDS: { label: string; prompt: string; icon: string }[] = [
  {
    label: "Write or improve a DAX calculation",
    prompt: "Workshop a calc",
    icon: '<svg class="msg-action-icon" viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M5.5 4.5 2.5 8l3 3.5M10.5 4.5l3 3.5-3 3.5M9 3.5 7 12.5" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  },
  {
    label: "Analyze the model",
    prompt: "Review data model",
    icon: '<svg class="msg-action-icon" viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M3 4h4v3H3zm6 0h4v3H9zM3 9h4v3H3zm6 0h4v3H9z" fill="none" stroke="currentColor" stroke-width="1.3"/></svg>',
  },
  {
    label: "Troubleshoot an issue",
    prompt: "Health Check",
    icon: '<svg class="msg-action-icon" viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M8 2.8 13.2 12H2.8L8 2.8zM8 6.2v2.8M8 11.2h.01" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  },
  {
    label: "Build next",
    prompt: "App tour",
    icon: '<svg class="msg-action-icon" viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M3.5 12.5V8.2M6.8 12.5V5.5M10.2 12.5V7M13 12.5V3.8" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>',
  },
];

/** Dock suggestion chips — keep in sync with `data-suggestion` in workbench HTML.
 * Each value must appear as a **literal substring** of this file (shell policy test). */
const CHAT_SUGGESTION_PROMPTS = [
  "Generate a maintenance plan for this Contoso model from the current Model Health audit. Separate safe Rune-can-act fixes from items that need my decision. Preview every write and wait for approval — do not delete or rename anything automatically.",
  "Create a % of total sales measure",
  "Explain this Sales Amount measure",
  "Check Standards on the open calc",
] as const;

/** Code AI action chip prompts (legacy strip under the formula / any reintroduced buttons). */
const CODE_AI_ACTION_PROMPTS = [
  "Improve this formula",
  "Explain this formula",
  "Optimize this formula",
] as const;

function clearThinkingTimers() {
  if (thinkingTimer != null) {
    window.clearTimeout(thinkingTimer);
    thinkingTimer = null;
  }
  if (thinkingRotateTimer != null) {
    window.clearInterval(thinkingRotateTimer);
    thinkingRotateTimer = null;
  }
  if (thinkingTimeout != null) {
    window.clearTimeout(thinkingTimeout);
    thinkingTimeout = null;
  }
}

function removeThinkingRow() {
  document.querySelectorAll(".msg.is-thinking").forEach((row) => row.remove());
}

function finishThinking(opts?: { status?: string; pose?: PoseId }) {
  clearThinkingTimers();
  removeThinkingRow();
  setPose(opts?.pose || "idle");
  setStatus(opts?.status || (takeover ? "Chat with Rune" : "Ready."));
}

function startThinking(opts?: { armTimeout?: boolean; status?: string }) {
  // armTimeout defaults on for normal chat; approve/resume MCP applies leave it off so a
  // slow Power BI write does not paint the 18s false-timeout bubble.
  const armTimeout = opts?.armTimeout !== false;
  clearThinkingTimers();
  removeThinkingRow();
  thinkingToken += 1;
  const token = thinkingToken;
  const log = $("log");
  if (!log) return;
  const row = document.createElement("div");
  row.className = "msg assistant is-thinking";
  row.setAttribute("aria-live", "polite");
  const avatar = document.createElement("img");
  avatar.className = "msg-avatar";
  avatar.src = "rune-mascot-dock.png";
  avatar.width = 28;
  avatar.height = 32;
  avatar.alt = "";
  row.appendChild(avatar);
  const body = document.createElement("div");
  body.className = "msg-body";
  const bubble = document.createElement("div");
  bubble.className = "bubble assistant thinking-bubble";
  const spinner = document.createElement("span");
  spinner.className = "thinking-spinner";
  spinner.setAttribute("aria-hidden", "true");
  const text = document.createElement("span");
  text.className = "thinking-text";
  let idx = 0;
  text.textContent = THINKING_MESSAGES[0];
  bubble.appendChild(spinner);
  bubble.appendChild(text);
  body.appendChild(bubble);
  row.appendChild(body);
  log.appendChild(row);
  log.scrollTop = log.scrollHeight;
  setPose("busy");
  setStatus(opts?.status || "Rune is thinking…");
  if (!reduceMotion) {
    thinkingRotateTimer = window.setInterval(() => {
      if (token !== thinkingToken) return;
      idx = (idx + 1) % THINKING_MESSAGES.length;
      text.textContent = THINKING_MESSAGES[idx];
    }, 1600);
  }
  if (!armTimeout) return;
  thinkingTimeout = window.setTimeout(() => {
    if (token !== thinkingToken) return;
    finishThinking({ status: takeover ? "Chat with Rune" : "Ready." });
    appendBubble(
      "assistant",
      "That turn took too long and timed out. Try again, or pick another starter — nothing was left mid-spell.",
    );
  }, THINKING_TIMEOUT_MS);
}

function appendBubble(role: "user" | "assistant", text: string, opts?: { actions?: boolean }) {
  const log = $("log");
  if (!log) return;
  removeThinkingRow();
  const row = document.createElement("div");
  row.className = "msg " + role;
  if (role === "assistant") {
    const avatar = document.createElement("img");
    avatar.className = "msg-avatar";
    avatar.src = "rune-mascot-dock.png";
    avatar.width = 28;
    avatar.height = 32;
    avatar.alt = "";
    row.appendChild(avatar);
  }
  const body = document.createElement("div");
  body.className = "msg-body";
  const bubble = document.createElement("div");
  bubble.className = "bubble " + role;
  bubble.textContent = text;
  body.appendChild(bubble);
  if (role === "assistant" && opts?.actions) {
    const actions = document.createElement("div");
    actions.className = "msg-actions";
    actions.setAttribute("role", "group");
    actions.setAttribute("aria-label", "Suggested starts");
    for (const card of CHAT_ACTION_CARDS) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "msg-action";
      btn.setAttribute("data-chat-action", card.prompt);
      btn.innerHTML = card.icon + "<span>" + card.label + "</span>";
      actions.appendChild(btn);
    }
    body.appendChild(actions);
  }
  row.appendChild(body);
  log.appendChild(row);
  log.scrollTop = log.scrollHeight;
  return bubble;
}

type UsageFooterPayload = {
  collapsed?: {
    visible?: boolean;
    calculated_cost_label?: string;
    savings_label?: string | null;
    pending?: boolean;
    local_only?: boolean;
  };
  details?: Record<string, unknown>;
};

function attachUsageFooter(after: HTMLElement, footer: UsageFooterPayload | null | undefined) {
  if (!efficiencyPrefs.showUsageDetails) return;
  const collapsed = footer?.collapsed;
  if (!collapsed || collapsed.visible === false) return;
  const wrap = document.createElement("div");
  wrap.className = "usage-footer";
  const summary = document.createElement("button");
  summary.type = "button";
  summary.className = "usage-footer-summary";
  const cost = document.createElement("span");
  cost.className = "tabular";
  cost.textContent = collapsed.calculated_cost_label || "Pricing unavailable";
  summary.appendChild(cost);
  if (collapsed.savings_label) {
    const sep = document.createElement("span");
    sep.textContent = "·";
    summary.appendChild(sep);
    const saved = document.createElement("span");
    saved.textContent = collapsed.savings_label;
    summary.appendChild(saved);
  }
  const chevron = document.createElement("span");
  chevron.textContent = "Usage details ▾";
  summary.appendChild(chevron);
  const details = document.createElement("div");
  details.className = "usage-footer-details";
  details.hidden = true;
  const d = footer?.details || {};
  const rows: [string, string][] = [
    ["API calls", String(d.api_attempts ?? "—")],
    ["Submitted input", d.input_total_tokens == null ? "Unavailable" : String(d.input_total_tokens)],
    ["Cache reads", d.cache_read_tokens == null ? "Unavailable" : String(d.cache_read_tokens)],
    ["Uncached input", d.input_uncached_tokens == null ? "Unavailable" : String(d.input_uncached_tokens)],
    ["Output tokens", d.output_total_tokens == null ? "Unavailable" : String(d.output_total_tokens)],
    ["Calculated API cost", d.calculated_cost == null ? "Pricing unavailable" : "$" + String(d.calculated_cost)],
    ["Coverage", String(d.coverage || "—")],
  ];
  for (const [label, value] of rows) {
    const row = document.createElement("div");
    row.className = "usage-row";
    row.innerHTML = "<span></span><span class=\"tabular\"></span>";
    (row.children[0] as HTMLElement).textContent = label;
    (row.children[1] as HTMLElement).textContent = value;
    details.appendChild(row);
  }
  summary.addEventListener("click", () => {
    details.hidden = !details.hidden;
    chevron.textContent = details.hidden ? "Usage details ▾" : "Usage details ▴";
  });
  wrap.appendChild(summary);
  wrap.appendChild(details);
  after.insertAdjacentElement("afterend", wrap);
}

const efficiencyPrefs = {
  showUsageDetails: true,
  showSessionCost: true,
};

function apiCall<T = any>(name: string, ...args: unknown[]): Promise<T | null> {
  const api = (window as any).pywebview && (window as any).pywebview.api;
  if (!api || typeof api[name] !== "function") return Promise.resolve(null);
  return Promise.resolve(api[name](...args)).catch(() => null);
}

function updateSessionCostLabel(payload?: { label?: string; empty?: boolean; empty_label?: string; visible?: boolean } | null) {
  const node = $("session-cost");
  if (!node) return;
  if (!efficiencyPrefs.showSessionCost || (payload && payload.visible === false)) {
    node.hidden = true;
    return;
  }
  node.hidden = false;
  if (!payload || payload.empty) {
    node.textContent = payload?.empty_label || "Session: —";
    return;
  }
  node.textContent = payload.label || "Session: —";
}

function syncHealthChatSuggestions(active: boolean) {
  // Health-stage starter only — never auto-submits; user click sends via existing suggestion handler.
  document.querySelectorAll<HTMLElement>(".chat-suggestion--health").forEach((el) => {
    el.hidden = !active;
  });
}

function selectHealthTab(tab: HealthTabId) {
  document.querySelectorAll<HTMLButtonElement>("[data-health-tab]").forEach((btn) => {
    const id = btn.getAttribute("data-health-tab");
    btn.setAttribute("aria-selected", id === tab ? "true" : "false");
  });
  document.querySelectorAll<HTMLElement>("[data-health-panel]").forEach((panel) => {
    const id = panel.getAttribute("data-health-panel");
    panel.hidden = id !== tab;
  });
  if (tab === "efficiency") refreshEfficiencyDashboard();
  if (tab === "model") refreshModelHealthDashboard(apiCall);
  // Health-stage + Model Health tab only — never on boot/Standards or AI Efficiency.
  syncHealthChatSuggestions(current === "health" && tab === "model");
}

function fmtTok(value: unknown): string {
  if (value == null) return "Unavailable";
  const n = Number(value);
  if (!Number.isFinite(n)) return "Unavailable";
  return n.toLocaleString();
}

function refreshEfficiencyDashboard() {
  apiCall<any>("efficiency_dashboard").then((dash) => {
    const empty = $("efficiency-empty");
    const kpis = $("efficiency-kpis");
    const body = $("efficiency-ledger-body");
    const foot = $("efficiency-footer");
    const subtitle = $("efficiency-subtitle");
    if (!dash) {
      if (empty) {
        empty.hidden = false;
        empty.textContent = "No usage recorded yet. AI requests will appear here.";
      }
      if (kpis) kpis.hidden = true;
      return;
    }
    if (subtitle && dash.subtitle) subtitle.textContent = dash.subtitle;
    if (empty) {
      empty.hidden = !dash.empty;
      empty.textContent = dash.empty_message || "No usage recorded yet. AI requests will appear here.";
    }
    if (kpis) kpis.hidden = !!dash.empty;
    const summary = dash.summary || {};
    const costNode = $("kpi-cost");
    const costMeta = $("kpi-cost-meta");
    if (costNode) {
      costNode.textContent =
        summary.calculated_cost != null
          ? "$" + summary.calculated_cost
          : summary.request_count
            ? "Pricing unavailable"
            : "—";
    }
    if (costMeta) {
      const req = summary.request_count ?? 0;
      const cov = summary.coverage || "empty";
      costMeta.textContent = req + " request(s) · coverage: " + cov;
    }
    const input = $("kpi-input");
    if (input) input.textContent = dash.empty ? "—" : fmtTok(summary.input_total_tokens);
    const output = $("kpi-output");
    if (output) output.textContent = dash.empty ? "—" : fmtTok(summary.output_total_tokens);
    const cache = $("kpi-cache");
    if (cache) cache.textContent = dash.empty ? "—" : fmtTok(summary.cache_read_tokens);
    if (body) {
      body.replaceChildren();
      const events = Array.isArray(dash.events) ? dash.events.slice().reverse() : [];
      for (const ev of events.slice(0, 40)) {
        const tr = document.createElement("tr");
        // Verified local/unbilled rows store calculated_cost "0"; billed hybrid/AI shells
        // leave it null — never paint missing cost as $0.
        const cost =
          ev.costs && ev.costs.calculated_cost != null
            ? "$" + ev.costs.calculated_cost
            : "Unavailable";
        const cells = [
          String(ev.timestamp_utc || "—"),
          String(ev.event_kind || "—"),
          String(ev.action || "—"),
          String(ev.status || "—"),
          cost,
        ];
        for (const text of cells) {
          const td = document.createElement("td");
          td.textContent = text;
          tr.appendChild(td);
        }
        body.appendChild(tr);
      }
    }
    if (foot) {
      const exclusions = Array.isArray(dash.known_exclusions) ? dash.known_exclusions.join(" ") : "";
      foot.textContent =
        "Catalog " +
        (dash.catalog_id || "—") +
        " · " +
        (dash.currency || "USD") +
        ". " +
        exclusions;
    }
  });
  apiCall<any>("session_usage_summary").then((s) => updateSessionCostLabel(s));
}

function syncEfficiencySettingsFromUi() {
  const showUsage = $("setting-show-usage") as HTMLInputElement | null;
  const showCost = $("setting-show-session-cost") as HTMLInputElement | null;
  efficiencyPrefs.showUsageDetails = !showUsage || showUsage.checked;
  efficiencyPrefs.showSessionCost = !showCost || showCost.checked;
  apiCall("efficiency_settings", {
    show_usage_details: efficiencyPrefs.showUsageDetails,
    show_session_cost: efficiencyPrefs.showSessionCost,
  });
  if (!efficiencyPrefs.showSessionCost) {
    updateSessionCostLabel({ visible: false });
    return;
  }
  // Keep the live total when session cost stays enabled — do not blank to "Session: —".
  apiCall<any>("session_usage_summary").then((s) => updateSessionCostLabel(s));
}

function ingestToolInvocation(detail: Record<string, unknown>) {
  // Forward PR #20 `rune:tool-invocation` into the durable ledger (no invented savings).
  apiCall("record_tool_invocation", detail).then(() => {
    if (!document.getElementById("health-efficiency")?.hidden) refreshEfficiencyDashboard();
    apiCall<any>("session_usage_summary").then((s) => updateSessionCostLabel(s));
  });
}

/** Live AG-UI tool-call cache (name + args) for approval cards. */
const liveToolCalls = new Map<string, { name: string; args: string }>();
const liveCallBoxes = new Map<string, HTMLElement>();
let approvalPending = false;

function resetLiveApprovalState() {
  approvalPending = false;
  liveToolCalls.clear();
  liveCallBoxes.clear();
}

function latestRealAssistantBubble(): HTMLElement | null {
  // Prefer the latest non-thinking assistant bubble — querySelector(":last-of-type") can
  // hit the thinking spinner bubble and the footer disappears when that row is removed.
  const log = $("log");
  if (!log) return null;
  const nodes = log.querySelectorAll(".bubble.assistant:not(.thinking-bubble)");
  return nodes.length ? (nodes[nodes.length - 1] as HTMLElement) : null;
}

function describeToolChange(args: Record<string, unknown> | null): string {
  const name = args && args.name ? "\u201c" + String(args.name) + "\u201d" : "";
  const what = ((args && args.operation) || "change") + " measure " + name;
  const base = String(what).charAt(0).toUpperCase() + String(what).slice(1);
  return base + (args && args.table ? " in table " + String(args.table) : "") + ".";
}

function parseToolArgs(text: string): Record<string, unknown> | null {
  try {
    const parsed = JSON.parse(text);
    return parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}

function showLiveToolCall(toolCallId: string) {
  const log = $("log");
  if (!log) return;
  finishThinking({ status: takeover ? "Chat with Rune" : "Ready." });
  const call = liveToolCalls.get(toolCallId) || { name: "?", args: "" };
  const args = parseToolArgs(call.args);
  const box = document.createElement("div");
  box.className = "call";
  const title = document.createElement("div");
  title.className = "call-title";
  title.textContent = "Proposed change: " + call.name;
  box.appendChild(title);
  const pre = document.createElement("pre");
  pre.className = "call-args";
  pre.textContent = args ? JSON.stringify(args, null, 2) : call.args;
  box.appendChild(pre);
  log.appendChild(box);
  liveCallBoxes.set(toolCallId, box);
  log.scrollTop = log.scrollHeight;
}

function showLiveApprovalCard(interrupt: any) {
  const log = $("log");
  if (!log || !interrupt) return;
  approvalPending = true;
  finishThinking({ status: "Waiting for your approval…" });
  const toolCallId = String(interrupt.toolCallId || "");
  const call = liveToolCalls.get(toolCallId) || { name: "?", args: "" };
  const args = parseToolArgs(call.args);
  const digest = String((interrupt.metadata && interrupt.metadata.args_digest) || "");
  const card = document.createElement("section");
  card.className = "card";
  card.setAttribute("data-card", "");
  const heading = document.createElement("h3");
  heading.textContent = "Approve this change?";
  card.appendChild(heading);
  const summary = document.createElement("p");
  summary.textContent = describeToolChange(args);
  card.appendChild(summary);
  const pre = document.createElement("pre");
  pre.className = "call-args";
  pre.textContent = args ? JSON.stringify(args, null, 2) : call.args;
  card.appendChild(pre);
  const fingerprint = document.createElement("p");
  fingerprint.className = "fingerprint";
  fingerprint.textContent = "Fingerprint of this exact change: " + digest.slice(0, 16);
  card.appendChild(fingerprint);
  const reason = document.createElement("input");
  reason.className = "reason";
  reason.type = "text";
  reason.placeholder = "Reason, if you decline (optional)";
  card.appendChild(reason);
  const row = document.createElement("div");
  row.className = "buttons";
  const approve = document.createElement("button");
  approve.type = "button";
  approve.className = "approve";
  approve.textContent = "Approve";
  approve.setAttribute("data-approve", "");
  const decline = document.createElement("button");
  decline.type = "button";
  decline.className = "decline";
  decline.textContent = "Decline";
  decline.setAttribute("data-decline", "");
  row.appendChild(approve);
  row.appendChild(decline);
  card.appendChild(row);
  const outcome = document.createElement("p");
  outcome.className = "outcome";
  card.appendChild(outcome);
  const box = liveCallBoxes.get(toolCallId);
  (box || log).appendChild(card);
  log.scrollTop = log.scrollHeight;

  function answer(approved: boolean) {
    approve.disabled = decline.disabled = reason.disabled = true;
    const why = approved ? null : reason.value.trim() || "Declined in the window.";
    apiCall<any>("respond", String(interrupt.id), approved, digest || null, why).then((reply) => {
      // apiCall returns null when the bridge is missing or throws — treat as failure so we
      // do not leave approvalPending + no-timeout thinking with no RUN_FINISHED coming.
      if (!reply || reply.ok === false) {
        outcome.textContent =
          "Not accepted: " + ((reply && reply.reason) || "bridge unavailable");
        approve.disabled = decline.disabled = reason.disabled = false;
        approvalPending = false;
        finishThinking({ status: takeover ? "Chat with Rune" : "Ready." });
        return;
      }
      // Keep approvalPending until TOOL_CALL_RESULT / non-interrupt RUN_FINISHED so Send
      // cannot race the in-flight resume (Session is still busy).
      card.dataset.answered = approved ? "approve" : "decline";
      if (approved) {
        startThinking({ armTimeout: false, status: "Applying change…" });
      } else {
        setStatus(takeover ? "Chat with Rune" : "Ready.");
        setPose("idle");
      }
    });
  }
  approve.addEventListener("click", () => answer(true));
  decline.addEventListener("click", () => answer(false));
}

function handleWorkbenchBridgeEvent(ev: any) {
  if (!ev || typeof ev !== "object") return;
  if (ev.type === "TOOL_CALL_START") {
    liveToolCalls.set(String(ev.toolCallId || ""), {
      name: String(ev.toolCallName || "?"),
      args: "",
    });
    return;
  }
  if (ev.type === "TOOL_CALL_ARGS") {
    const row = liveToolCalls.get(String(ev.toolCallId || ""));
    if (row) row.args += String(ev.delta || "");
    return;
  }
  if (ev.type === "TOOL_CALL_END") {
    showLiveToolCall(String(ev.toolCallId || ""));
    return;
  }
  if (ev.type === "TOOL_CALL_RESULT") {
    const toolCallId = String(ev.toolCallId || "");
    const box = liveCallBoxes.get(toolCallId);
    const prior = box && box.querySelector("[data-card]");
    if (prior) prior.remove();
    approvalPending = false;
    finishThinking({ status: takeover ? "Chat with Rune" : "Ready." });
    const text = typeof ev.content === "string" ? ev.content : JSON.stringify(ev.content);
    const note = document.createElement("p");
    note.className = "outcome";
    note.textContent = "Result: " + text;
    (box || $("log"))?.appendChild(note);
    return;
  }
  if (ev.type === "TEXT_MESSAGE_CONTENT" && ev.delta) {
    // Live stream path: end thinking as soon as content arrives, then append/extend bubble.
    finishThinking({ status: takeover ? "Chat with Rune" : "Rune is writing…", pose: "busy" });
    const log = $("log");
    if (!log) return;
    let bubble = log.querySelector(
      ".bubble.assistant:not(.thinking-bubble)[data-message-id=\"" + String(ev.messageId || "") + "\"]",
    ) as HTMLElement | null;
    if (!bubble) {
      bubble = document.createElement("div");
      bubble.className = "bubble assistant";
      if (ev.messageId) bubble.setAttribute("data-message-id", String(ev.messageId));
      bubble.textContent = "";
      log.appendChild(bubble);
    }
    bubble.textContent = (bubble.textContent || "") + String(ev.delta || "");
    log.scrollTop = log.scrollHeight;
    return;
  }
  if (ev.type === "RUNE_USAGE") {
    // Metadata only while an approval card is up — do not idle/Ready over waiting status.
    if (!approvalPending) {
      finishThinking({ status: takeover ? "Chat with Rune" : "Ready." });
    } else {
      clearThinkingTimers();
      removeThinkingRow();
    }
    const last = latestRealAssistantBubble();
    if (last) attachUsageFooter(last, ev.footer);
    updateSessionCostLabel(ev.sessionCost);
    if (!document.getElementById("health-efficiency")?.hidden) refreshEfficiencyDashboard();
    return;
  }
  if (ev.type === "RUN_FINISHED") {
    const outcome = ev.outcome || {};
    if (outcome.type === "interrupt" && Array.isArray(outcome.interrupts) && outcome.interrupts.length) {
      showLiveApprovalCard(outcome.interrupts[0]);
      return;
    }
    approvalPending = false;
    finishThinking({ status: takeover ? "Chat with Rune" : "Ready." });
    return;
  }
  if (ev.type === "RUN_ERROR") {
    approvalPending = false;
    finishThinking();
    appendBubble("assistant", "Error: " + (ev.message || "run failed"));
  }
}

const chatBridgeBatch: { receive(batch: unknown): void } = {
  receive(batch: unknown) {
    const items = Array.isArray(batch) ? batch : [];
    for (const item of items) {
      const ev = item && typeof item === "object" && "event" in (item as any) ? (item as any).event : item;
      handleWorkbenchBridgeEvent(ev);
    }
  },
};
(window as any).chatBridge = chatBridgeBatch;

function newChat() {
  const log = $("log");
  if (!log) return;
  clearThinkingTimers();
  thinkingToken += 1;
  // Drop any open approval lock / tool-call caches — the card DOM is gone with the log.
  resetLiveApprovalState();
  const project = openProjects.find((p) => p.id === selectedProjectId) || null;
  log.replaceChildren();
  takeoverChatting = false;
  if (takeover) {
    syncExpandControl();
  } else {
    appendBubble("assistant", sessionOpenerFor(project), { actions: true });
  }
  setPose("idle");
  setStatus(takeover ? "New chat · with Rune" : "New chat");
  document.dispatchEvent(new CustomEvent("rune:new-chat"));
}

function offlineStarterReply(text: string): string | null {
  const q = text.trim().toLowerCase();
  if (q === "app tour") {
    return "Tour stub — Standards holds your rules, Model shows Contoso tables, Code is where we forge DAX, History/Canvas/Health follow. Pick another starter or ask anything.";
  }
  if (q === "workshop a calc") {
    return "Opening Code — open a calc from the dock or say New Calc, then we can rewrite, highlight, and Apply from chat.";
  }
  if (q === "review data model") {
    return "Opening Model — search tables, click a relationship for the details strip, and tell me what looks cursed.";
  }
  if (q === "health check") {
    return "Opening Health → Model Health. Contoso’s local audit is already loaded — pick a category and Ask Rune when you want help. AI Efficiency stays on the sibling tab.";
  }
  if (q === MAINTENANCE_PLAN_PROMPT.toLowerCase() || q === "generate maintenance plan") {
    return (
      "Here’s a local Contoso maintenance plan sketch (no writes yet):\n" +
      "• Rune can act — set 11 format strings, hide key/ID columns, draft 9 descriptions, assign 6 folders\n" +
      "• Needs your decision — renames, deletes, business definitions\n" +
      "Approve any write before it lands. Opening Health never starts this — you clicked the suggestion."
    );
  }
  return null;
}

function completeLocalChatReply(text: string, starter?: (typeof TAKEOVER_STARTERS)[number]) {
  const token = thinkingToken;
  thinkingTimer = window.setTimeout(() => {
    if (token !== thinkingToken) return;
    if (starter?.stage && isStage(starter.stage)) {
      lastStageBeforeTakeover = starter.stage;
      if (takeover) exitTakeover();
      switchStage(starter.stage);
    }
    const starterReply = offlineStarterReply(text);
    finishThinking();
    appendBubble(
      "assistant",
      starterReply ||
        "Scaffold reply (offline / demo). Try “highlight the SUM”, “rewrite to SUMX”, or “apply” on the Code stage.",
    );
  }, 450);
}

function hasLiveChatBridge(): boolean {
  const bridge = (window as any).chatBridge;
  return !!(bridge && typeof bridge.receive === "function");
}

function sendChatMessage(raw: string) {
  const text = String(raw || "").trim();
  if (!text || approvalPending) return;
  const input = $("input") as HTMLTextAreaElement | null;
  if (input) input.value = "";
  if (takeover && !takeoverChatting) {
    takeoverChatting = true;
    syncExpandControl();
  }
  appendBubble("user", text);
  startThinking();

  // Demo formula / exact apply intents win over New Calc bare-name binding.
  if (tryDemoFormulaChat(text)) {
    const token = thinkingToken;
    thinkingTimer = window.setTimeout(() => {
      if (token !== thinkingToken) return;
      finishThinking();
    }, 500);
    return;
  }

  const starter = TAKEOVER_STARTERS.find((s) => s.prompt.toLowerCase() === text.toLowerCase());
  if (starter?.stage && isStage(starter.stage)) {
    lastStageBeforeTakeover = starter.stage;
  }

  // Starters must not be swallowed as a New Calc name while drafting.
  if (!starter && tryBindNewCalcChat(text)) {
    const token = thinkingToken;
    thinkingTimer = window.setTimeout(() => {
      if (token !== thinkingToken) return;
      finishThinking();
    }, 500);
    return;
  }

  const api = (window as any).pywebview && (window as any).pywebview.api;
  const liveBridge = hasLiveChatBridge();
  // Workbench --demo has api.send but no chatBridge/Pusher — local completion avoids stuck thinking.
  const useLocal =
    demoMode || !api || typeof api.send !== "function" || !liveBridge || !!offlineStarterReply(text);

  if (useLocal) {
    completeLocalChatReply(text, starter);
    return;
  }

  const token = thinkingToken;
  Promise.resolve(api.send(text)).then(
    (reply: any) => {
      if (token !== thinkingToken) return;
      if (reply && reply.ok === false) {
        finishThinking();
        appendBubble("assistant", "Not sent: " + (reply.reason || "refused"));
        return;
      }
      // Live path: AG-UI/Pusher should deliver content. Keep thinking until then / timeout.
    },
    () => {
      if (token !== thinkingToken) return;
      finishThinking();
      appendBubble("assistant", "Send failed — try again.");
    },
  );
}

function normalizeProjects(raw: unknown): OpenProject[] {
  if (!Array.isArray(raw)) return [];
  const out: OpenProject[] = [];
  for (const item of raw) {
    if (!item || typeof item !== "object") continue;
    const row = item as Record<string, unknown>;
    const name = String(row.name || "").trim();
    const id = String(row.id || row.path || name).trim();
    if (!id || !name) continue;
    out.push({
      id,
      name,
      path: row.path != null ? String(row.path) : undefined,
      source: row.source != null ? String(row.source) : undefined,
    });
  }
  return out;
}

/**
 * Hook for real Desktop enumeration later.
 * Prefer bridge `list_open_projects` when exposed; else configured / demo list.
 */
function discoverOpenProjects(): Promise<OpenProject[]> {
  const api = (window as any).pywebview && (window as any).pywebview.api;
  if (api && typeof api.list_open_projects === "function") {
    return Promise.resolve(api.list_open_projects()).then(
      (raw: unknown) => {
        const list = normalizeProjects(raw);
        if (list.length) {
          discoverySource = "bridge";
          return list;
        }
        discoverySource = "demo";
        return openProjects.length ? openProjects : DEMO_OPEN_PROJECTS.slice();
      },
      () => {
        discoverySource = "demo";
        return openProjects.length ? openProjects : DEMO_OPEN_PROJECTS.slice();
      },
    );
  }
  discoverySource = openProjects === DEMO_OPEN_PROJECTS ? "demo" : discoverySource;
  return Promise.resolve(openProjects.length ? openProjects.slice() : DEMO_OPEN_PROJECTS.slice());
}

function showSplash() {
  const splash = $("launch-splash");
  if (!splash || splashVisible || loadReady) return;
  splash.hidden = false;
  splashVisible = true;
  document.dispatchEvent(new CustomEvent("rune:splash", { detail: { visible: true } }));
}

function hideSplash() {
  const splash = $("launch-splash");
  if (splash) splash.hidden = true;
  if (splashVisible) {
    splashVisible = false;
    document.dispatchEvent(new CustomEvent("rune:splash", { detail: { visible: false } }));
  }
}

function clearSplashTimer() {
  if (splashTimer != null) {
    window.clearTimeout(splashTimer);
    splashTimer = null;
  }
}

function armSplashTimer() {
  clearSplashTimer();
  if (loadReady || sessionActive) return;
  if (splashThresholdMs <= 0) {
    showSplash();
    return;
  }
  splashTimer = window.setTimeout(() => {
    splashTimer = null;
    if (!loadReady) showSplash();
  }, splashThresholdMs);
}

function renderProjectList(projects: OpenProject[]) {
  const list = $("launch-project-list");
  const empty = $("launch-projects-empty");
  const hint = $("launch-projects-hint");
  const launch = $("launch-session") as HTMLButtonElement | null;
  if (!list) return;

  list.replaceChildren();
  if (!projects.length) {
    if (empty) empty.hidden = false;
    selectedProjectId = null;
    if (launch) launch.disabled = true;
    return;
  }
  if (empty) empty.hidden = true;
  if (hint) {
    hint.textContent =
      discoverySource === "bridge"
        ? "Projects open in Power BI Desktop."
        : "Demo list — real Desktop discovery hooks in later.";
  }

  if (!selectedProjectId || !projects.some((p) => p.id === selectedProjectId)) {
    selectedProjectId = projects[0].id;
  }

  projects.forEach((project) => {
    const li = document.createElement("li");
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "launch-project-option";
    btn.setAttribute("role", "option");
    btn.setAttribute("aria-selected", project.id === selectedProjectId ? "true" : "false");
    btn.dataset.projectId = project.id;

    const name = document.createElement("span");
    name.className = "launch-project-name";
    name.textContent = project.name;
    btn.appendChild(name);

    if (project.path) {
      const path = document.createElement("span");
      path.className = "launch-project-path";
      path.textContent = project.path;
      btn.appendChild(path);
    }

    btn.addEventListener("click", () => {
      selectedProjectId = project.id;
      list.querySelectorAll(".launch-project-option").forEach((node) => {
        node.setAttribute(
          "aria-selected",
          (node as HTMLElement).dataset.projectId === selectedProjectId ? "true" : "false",
        );
      });
      if (launch) launch.disabled = false;
    });

    li.appendChild(btn);
    list.appendChild(li);
  });

  if (launch) launch.disabled = !selectedProjectId;
}

function showWelcome() {
  const welcome = $("launch-welcome");
  if (welcome) welcome.hidden = false;
  document.body.classList.add("launch-boot");
  document.body.classList.remove("session-active");
  setStatus("Choose a project");
  document.dispatchEvent(new CustomEvent("rune:welcome", { detail: { visible: true } }));
}

function hideWelcome() {
  const welcome = $("launch-welcome");
  if (welcome) welcome.hidden = true;
  document.dispatchEvent(new CustomEvent("rune:welcome", { detail: { visible: false } }));
}

function launchSession(projectId?: string): boolean {
  const id = projectId || selectedProjectId;
  const project = openProjects.find((p) => p.id === id) || null;
  if (!project) return false;

  selectedProjectId = project.id;
  hideSplash();
  hideWelcome();
  clearSplashTimer();

  const chrome = $("workbench-chrome");
  if (chrome) chrome.hidden = false;
  document.body.classList.remove("launch-boot");
  document.body.classList.add("session-active");
  sessionActive = true;

  const log = $("log");
  if (log) log.replaceChildren();
  // One session file everywhere: composer + Code dock follow the launch pick.
  syncConnectedFile({ refreshCode: true });
  // Bind History + Canvas to the launched file — same key connectSessionFile reloads later.
  void loadHistoryForConnectedFile(project.id);
  void loadCanvasForFile(project.id);
  // Owner-locked: Launch session opens full-size Rune chat (takeover), not Standards-first.
  // Expand hero carries the greeting; thread stays empty until a starter or typed send.
  enterTakeover();
  setStatus("Session · " + project.name);
  setPose("celebrating");
  window.setTimeout(() => setPose("idle"), 900);
  document.dispatchEvent(
    new CustomEvent("rune:session-launched", {
      detail: { project, takeover: true },
    }),
  );
  return true;
}

function markLoadReady() {
  if (loadReady) return;
  loadReady = true;
  clearSplashTimer();
  hideSplash();
  if (sessionActive) return;
  showWelcome();
  discoverOpenProjects().then((projects) => {
    openProjects = projects;
    renderProjectList(openProjects);
    if (!sessionActive) syncConnectedFile({ refreshCode: false });
  });
}

function wireLaunch() {
  $("launch-tutorial")?.addEventListener("click", () => {
    setStatus("Tutorial stub — we’ll build this out later");
    document.dispatchEvent(new CustomEvent("rune:tutorial-stub"));
  });
  $("launch-session")?.addEventListener("click", () => {
    launchSession();
  });
  armSplashTimer();
}

/** Exact-ish apply intents only — avoids stealing any send that merely contains “apply”. */
function isApplyChatIntent(q: string): boolean {
  return /^(?:please\s+)?apply(?:\s+(?:it|this|that|the\s+(?:formula|calc|calculation)))?\.?$/.test(q);
}

/** Demo/offline: Rune drives the formula box from chat phrases. */
function tryDemoFormulaChat(text: string): boolean {
  const q = text.trim().toLowerCase();
  if (!q) return false;

  if (isApplyChatIntent(q)) {
    if (current !== "code") switchStage("code");
    // applyCodeCalc posts its own success/refusal bubble — don't double-post.
    const ok = applyCodeCalc();
    setPose(ok ? "celebrating" : "idle");
    if (ok) setStatus("Applied from chat");
    return true;
  }

  if (/\bhighlight\b/.test(q) && /\bsum\b/.test(q)) {
    if (current !== "code") switchStage("code");
    const ok = highlightCodeText("SUM");
    appendBubble(
      "assistant",
      ok
        ? "Highlighted SUM in the formula box — tweak it or ask me to rewrite to SUMX."
        : "I couldn't find SUM in the open formula. Open a calc that uses it, then ask again.",
    );
    setPose(ok ? "casting" : "idle");
    setStatus(ok ? "Highlighted SUM" : "Highlight missed");
    return true;
  }

  if ((/\brewrite\b/.test(q) || /\bchange\b/.test(q) || /\bconvert\b/.test(q)) && /\bsumx\b/.test(q)) {
    if (current !== "code") switchStage("code");
    const before = getCodeDraft();
    const rewritten = rewriteSalesAmountToSumx(before);
    if (!rewritten) {
      appendBubble(
        "assistant",
        "I need a Contoso-style SUM ( 'Fact Sales'[Amount] ) pattern open to rewrite to SUMX. Open Sales Amount, then ask again.",
      );
      setPose("idle");
      setStatus("Rewrite missed");
      return true;
    }
    setCodeDraft(rewritten, { focus: true });
    lastFormulaTouchSource = "ai";
    highlightCodeText("SUMX");
    appendBubble(
      "assistant",
      "Rewrote SUM → SUMX in the formula box (on the undo stack). Say “apply” when you want it committed to the calc list.",
    );
    setPose("casting");
    setStatus("Formula rewritten");
    return true;
  }

  const setMatch = text.match(/^(?:set|put|use)\s+formula\s*(?:to|=)\s*([\s\S]+)$/i);
  if (setMatch) {
    if (current !== "code") switchStage("code");
    setCodeDraft(setMatch[1].trim(), { focus: true });
    appendBubble("assistant", "Dropped that into the formula box. Undo works if you hate it; say “apply” to keep it.");
    setPose("casting");
    setStatus("Formula set from chat");
    return true;
  }

  return false;
}

function wireLocalChat() {
  const input = $("input") as HTMLInputElement | HTMLTextAreaElement | null;
  const send = $("send") as HTMLButtonElement | null;
  if (!input || !send) return;

  send.addEventListener("click", () => sendChatMessage(input.value));
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendChatMessage(input.value);
    }
  });
  $("takeover-starters")?.addEventListener("click", (e) => {
    const btn = (e.target as HTMLElement | null)?.closest("[data-starter]") as HTMLElement | null;
    if (!btn) return;
    const id = btn.getAttribute("data-starter") || "";
    const starter = TAKEOVER_STARTERS.find((s) => s.id === id);
    if (!starter) return;
    sendChatMessage(starter.prompt);
  });
  $("log")?.addEventListener("click", (e) => {
    const btn = (e.target as HTMLElement | null)?.closest("[data-chat-action]") as HTMLElement | null;
    if (!btn) return;
    const prompt = btn.getAttribute("data-chat-action") || "";
    if (prompt) sendChatMessage(prompt);
  });
  $("chat-suggestions")?.addEventListener("click", (e) => {
    const btn = (e.target as HTMLElement | null)?.closest("[data-suggestion]") as HTMLElement | null;
    if (!btn) return;
    const prompt = btn.getAttribute("data-suggestion") || "";
    if (prompt) sendChatMessage(prompt);
  });
  const sessionFile = $("session-file") as HTMLSelectElement | null;
  if (sessionFile) {
    syncConnectedFile({ refreshCode: false });
    sessionFile.addEventListener("change", () => {
      const next = sessionFile.value;
      if (!next || next === selectedProjectId) return;
      connectSessionFile(next);
    });
  }
}

function isModelTable(value: string): value is ModelTableId {
  return MODEL_TABLES.some((t) => t.id === value);
}

function isModelEdge(value: string): value is ModelEdgeId {
  return MODEL_EDGES.some((e) => e.id === value);
}

function isModelLayout(value: string): value is ModelLayoutId {
  return value === "star" || value === "left-right" || value === "top-bottom";
}

function tableLabel(id: ModelTableId): string {
  return MODEL_TABLES.find((t) => t.id === id)?.label || id;
}

function relatedTables(id: ModelTableId): Set<ModelTableId> {
  const related = new Set<ModelTableId>([id]);
  MODEL_EDGES.forEach((edge) => {
    if (edge.from === id) related.add(edge.to);
    if (edge.to === id) related.add(edge.from);
  });
  return related;
}

function hideRelationshipStrip() {
  const strip = $("model-rel-strip");
  if (strip) strip.hidden = true;
}

function hideRelationshipPropose() {
  const strip = $("model-rel-propose");
  if (strip) strip.hidden = true;
  modelRelDraft = null;
}

function fieldRefLabel(ref: ModelFieldRef): string {
  return tableLabel(ref.table) + "[" + ref.field + "]";
}

/** Stub Rune evaluation for a field→field relationship draft (demo). */
function evaluateRelationshipDraft(from: ModelFieldRef, to: ModelFieldRef): string {
  if (from.table === to.table) {
    return "Same table — Rune would refuse this link.";
  }
  const existing = MODEL_EDGES.find(
    (e) =>
      (e.from === from.table && e.to === to.table && e.fromColumn === from.field && e.toColumn === to.field) ||
      (e.from === to.table && e.to === from.table && e.fromColumn === to.field && e.toColumn === from.field),
  );
  if (existing) return "Already modeled — review the existing edge instead.";
  if (from.field === to.field) return "Matching names — Rune suggests Many-to-one (*:1), Single cross-filter.";
  return "Rune would confirm cardinality after a model peek (stub).";
}

function showRelationshipPropose(draft: ModelRelDraft) {
  modelRelDraft = draft;
  hideRelationshipStrip();
  selectedModelEdge = null;
  drawModelEdges();
  const strip = $("model-rel-propose");
  const line = $("model-rel-propose-line");
  const evalEl = $("model-rel-propose-eval");
  if (line) line.textContent = fieldRefLabel(draft.from) + " → " + fieldRefLabel(draft.to);
  if (evalEl) evalEl.textContent = draft.evaluation;
  if (strip) strip.hidden = false;
}

function applyRelationshipDraft() {
  if (!modelRelDraft) return;
  if (!assertDemoWrite("apply relationships")) return;
  const draft = modelRelDraft;
  const title = fieldRefLabel(draft.from) + " → " + fieldRefLabel(draft.to);
  // Demo stub: no schema mutation yet — keep the proposal visible as a toast-style status.
  setStatus("Relationship apply stub · " + title);
  setPose("casting");
  window.setTimeout(() => setPose("idle"), 700);
  recordHistoryChange({
    objectKey: "relationship:" + draft.from.table + "." + draft.from.field + ">" + draft.to.table + "." + draft.to.field,
    title,
    description: "Updated relationship",
    kind: "relationship",
    source: "manual",
    status: "modified",
    diff: `+ ${title}\n  ${draft.evaluation || ""}`.trim(),
    properties: [
      { name: "From", before: "—", after: fieldRefLabel(draft.from) },
      { name: "To", before: "—", after: fieldRefLabel(draft.to) },
    ],
    validation: { tests: "Relationship draft · stub", standards: "Naming · review" },
  });
  document.dispatchEvent(
    new CustomEvent("rune:model-rel-apply", {
      detail: { draft },
    }),
  );
  hideRelationshipPropose();
}

function cancelRelationshipDraft() {
  document.dispatchEvent(
    new CustomEvent("rune:model-rel-cancel", {
      detail: { draft: modelRelDraft },
    }),
  );
  hideRelationshipPropose();
}

function renderModelNodeFields() {
  MODEL_TABLES.forEach((table) => {
    const list = document.getElementById("fields-" + table.id);
    if (!list) return;
    list.style.setProperty("--model-field-visible", String(MODEL_FIELD_VISIBLE));
    list.innerHTML = table.fields
      .map((field) => {
        const kindLabel = field.kind === "key" ? "K" : field.kind === "measure" ? "M" : "C";
        return (
          '<li><button type="button" class="model-field" draggable="true" ' +
          'data-table="' +
          table.id +
          '" data-field="' +
          field.name +
          '" data-field-kind="' +
          field.kind +
          '" title="Drag onto another field to propose a relationship">' +
          '<span class="model-field-kind" data-kind="' +
          field.kind +
          '">' +
          kindLabel +
          "</span>" +
          '<span class="model-field-name">' +
          field.name +
          "</span></button></li>"
        );
      })
      .join("");
  });
}

function setModelNodeOpen(id: ModelTableId, open: boolean) {
  const node = document.getElementById("node-" + id);
  const chevron = node?.querySelector(
    '.model-node-chevron[data-table-expand="' + id + '"]',
  ) as HTMLButtonElement | null;
  const list = document.getElementById("fields-" + id);
  if (!node || !list) return;
  node.classList.toggle("is-open", open);
  if (chevron) {
    chevron.setAttribute("aria-expanded", open ? "true" : "false");
    chevron.title = open ? "Collapse fields" : "Expand fields";
    chevron.setAttribute(
      "aria-label",
      (open ? "Collapse " : "Expand ") + (MODEL_TABLES.find((t) => t.id === id)?.label || id) + " fields",
    );
  }
  list.hidden = !open;
  if (open) modelNodeOpen.add(id);
  else modelNodeOpen.delete(id);
  // Keep edges aligned after height change without moving the node's origin.
  window.requestAnimationFrame(() => drawModelEdges());
}

function toggleModelNodeOpen(id: ModelTableId) {
  setModelNodeOpen(id, !modelNodeOpen.has(id));
}

function proposeFieldRelationship(from: ModelFieldRef, to: ModelFieldRef) {
  if (from.table === to.table && from.field === to.field) return;
  const evaluation = evaluateRelationshipDraft(from, to);
  showRelationshipPropose({ from, to, evaluation });
  document.dispatchEvent(
    new CustomEvent("rune:model-rel-propose", {
      detail: { from, to, evaluation },
    }),
  );
}

function wireModelFieldDrag() {
  const diagram = $("model-diagram");
  if (!diagram) return;

  diagram.addEventListener("dragstart", (e) => {
    const fieldBtn = (e.target as HTMLElement | null)?.closest(".model-field") as HTMLElement | null;
    if (!fieldBtn) return;
    const table = fieldBtn.getAttribute("data-table") || "";
    const field = fieldBtn.getAttribute("data-field") || "";
    if (!isModelTable(table) || !field) {
      e.preventDefault();
      return;
    }
    modelFieldDrag = { table, field };
    fieldBtn.classList.add("is-dragging");
    e.dataTransfer?.setData(
      "application/x-rune-model-field",
      JSON.stringify(modelFieldDrag),
    );
    e.dataTransfer?.setData("text/plain", tableLabel(table) + "[" + field + "]");
    if (e.dataTransfer) e.dataTransfer.effectAllowed = "link";
  });

  diagram.addEventListener("dragend", (e) => {
    const fieldBtn = (e.target as HTMLElement | null)?.closest(".model-field") as HTMLElement | null;
    fieldBtn?.classList.remove("is-dragging");
    document.querySelectorAll(".model-field.is-drop-target").forEach((el) => el.classList.remove("is-drop-target"));
    modelFieldDrag = null;
  });

  diagram.addEventListener("dragover", (e) => {
    const fieldBtn = (e.target as HTMLElement | null)?.closest(".model-field") as HTMLElement | null;
    if (!fieldBtn || !modelFieldDrag) return;
    e.preventDefault();
    if (e.dataTransfer) e.dataTransfer.dropEffect = "link";
    document.querySelectorAll(".model-field.is-drop-target").forEach((el) => el.classList.remove("is-drop-target"));
    fieldBtn.classList.add("is-drop-target");
  });

  diagram.addEventListener("dragleave", (e) => {
    const fieldBtn = (e.target as HTMLElement | null)?.closest(".model-field") as HTMLElement | null;
    fieldBtn?.classList.remove("is-drop-target");
  });

  diagram.addEventListener("drop", (e) => {
    const fieldBtn = (e.target as HTMLElement | null)?.closest(".model-field") as HTMLElement | null;
    if (!fieldBtn) return;
    e.preventDefault();
    fieldBtn.classList.remove("is-drop-target");
    const table = fieldBtn.getAttribute("data-table") || "";
    const field = fieldBtn.getAttribute("data-field") || "";
    if (!isModelTable(table) || !field || !modelFieldDrag) return;
    proposeFieldRelationship(modelFieldDrag, { table, field });
    modelFieldDrag = null;
  });
}

function fillDetailsStrip(title: string, rows: [string, string][]) {
  const strip = $("model-rel-strip");
  const details = $("model-rel-details");
  const titleEl = $("model-rel-strip-title");
  if (!strip || !details) return;
  if (titleEl) titleEl.textContent = title;
  details.innerHTML = rows
    .map(
      ([label, value]) =>
        "<div><dt>" + label + "</dt><dd>" + value + "</dd></div>",
    )
    .join("");
  strip.hidden = false;
}

function showRelationshipStrip(edge: ModelEdgeInfo) {
  fillDetailsStrip("Relationship", [
    ["From", tableLabel(edge.from) + "[" + edge.fromColumn + "]"],
    ["To", tableLabel(edge.to) + "[" + edge.toColumn + "]"],
    ["Cardinality", edge.cardinality],
    ["Status", edge.active ? "Active" : "Inactive"],
    ["Cross-filter", edge.crossFilter],
  ]);
}

function showTableDetailsStrip(id: ModelTableId) {
  const table = MODEL_TABLES.find((t) => t.id === id);
  if (!table) return;
  const related = [...relatedTables(id)]
    .filter((t) => t !== id)
    .map((t) => tableLabel(t))
    .join(", ") || "None";
  const keys = table.fields.filter((f) => f.kind === "key").map((f) => f.name).join(", ") || "—";
  fillDetailsStrip("Table", [
    ["Name", table.label],
    ["Kind", table.kind === "Fact" ? "Fact" : "Dimension"],
    ["Fields", String(table.fields.length)],
    ["Keys", keys],
    ["Related", related],
  ]);
}

function applyModelLayout(layout: ModelLayoutId) {
  modelLayout = layout;
  const positions = MODEL_LAYOUTS[layout];
  MODEL_TABLES.forEach((table) => {
    const node = document.getElementById("node-" + table.id) as HTMLElement | null;
    const pos = positions[table.id];
    if (!node || !pos) return;
    // Center % from layout → top-left origin so open/close does not jump the block.
    node.style.left = "calc(" + pos.x + "% - " + MODEL_NODE_W / 2 + "px)";
    node.style.top = "calc(" + pos.y + "% - " + MODEL_NODE_H / 2 + "px)";
  });
  drawModelEdges();
}

function drawModelEdges() {
  const diagram = $("model-diagram");
  const svg = $("model-edges") as SVGSVGElement | null;
  if (!diagram || !svg) return;
  const width = diagram.clientWidth || 1;
  const height = diagram.clientHeight || 1;
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("width", String(width));
  svg.setAttribute("height", String(height));

  const centerOf = (id: ModelTableId) => {
    const pos = MODEL_LAYOUTS[modelLayout][id];
    if (!pos) return { x: 0, y: 0 };
    return { x: (pos.x / 100) * width, y: (pos.y / 100) * height };
  };

  const related = selectedModelTable ? relatedTables(selectedModelTable) : new Set<ModelTableId>();
  const parts: string[] = [];
  MODEL_EDGES.forEach((edge) => {
    const a = centerOf(edge.from);
    const b = centerOf(edge.to);
    const selected = selectedModelEdge === edge.id;
    const lit =
      selected ||
      (!!selectedModelTable &&
        related.has(edge.from) &&
        related.has(edge.to) &&
        (edge.from === selectedModelTable || edge.to === selectedModelTable));
    const cls = selected ? "model-edge is-selected" : lit ? "model-edge is-related" : "model-edge";
    parts.push(
      `<line class="model-edge-hit" data-edge="${edge.id}" x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" />`,
      `<line class="${cls}" data-edge="${edge.id}" x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" />`,
    );
  });
  svg.innerHTML = parts.join("");
}

function clearModelHighlights() {
  document.querySelectorAll<HTMLButtonElement>(".model-table-list [data-table]").forEach((btn) => {
    btn.classList.remove("is-selected");
  });
  document.querySelectorAll<HTMLElement>(".model-node[data-table]").forEach((node) => {
    node.classList.remove("is-selected", "is-related");
  });
}

function selectModelTable(id: ModelTableId) {
  selectedModelTable = id;
  selectedModelEdge = null;
  hideRelationshipPropose();
  const related = relatedTables(id);

  clearModelHighlights();
  document.querySelectorAll<HTMLButtonElement>(".model-table-list [data-table]").forEach((btn) => {
    const table = btn.getAttribute("data-table") || "";
    btn.classList.toggle("is-selected", table === id);
  });
  document.querySelectorAll<HTMLElement>(".model-node[data-table]").forEach((node) => {
    const table = node.getAttribute("data-table") || "";
    node.classList.toggle("is-selected", table === id);
    node.classList.toggle("is-related", table !== id && isModelTable(table) && related.has(table));
  });
  showTableDetailsStrip(id);
  drawModelEdges();
  updateModelMinimap();
}

function selectModelEdge(id: ModelEdgeId) {
  const edge = MODEL_EDGES.find((e) => e.id === id);
  if (!edge) return;
  selectedModelEdge = id;
  selectedModelTable = null;
  clearModelHighlights();
  document.querySelectorAll<HTMLElement>(".model-node[data-table]").forEach((node) => {
    const table = node.getAttribute("data-table") || "";
    const connected = table === edge.from || table === edge.to;
    node.classList.toggle("is-related", connected);
    node.classList.toggle("is-selected", false);
  });
  showRelationshipStrip(edge);
  drawModelEdges();
}

function clearModelEdgeSelection() {
  selectedModelEdge = null;
  hideRelationshipStrip();
  drawModelEdges();
}

function filterModelTables(query: string) {
  const q = query.trim().toLowerCase();
  let visible = 0;
  document.querySelectorAll<HTMLLIElement>("#model-table-list > li").forEach((li) => {
    const btn = li.querySelector("button");
    const label = (btn?.textContent || "").toLowerCase();
    const show = !q || label.includes(q);
    li.hidden = !show;
    if (show) visible += 1;
  });
  const empty = $("model-table-empty");
  if (empty) empty.hidden = visible > 0;
}

const MODEL_ZOOM_MIN = 0.45;
const MODEL_ZOOM_MAX = 2.8;
const MODEL_ZOOM_STEP = 1.12;
const MODEL_NODE_W = 168;
const MODEL_NODE_H = 56;

let modelZoom = 1;
let modelPanX = 0;
let modelPanY = 0;
let modelCameraFocused = false;
let modelRelDraft: ModelRelDraft | null = null;
let modelFieldDrag: ModelFieldRef | null = null;
const modelNodeOpen = new Set<ModelTableId>();

function modelViewportSize(): { width: number; height: number } {
  const viewport = $("model-viewport");
  return {
    width: viewport?.clientWidth || 1,
    height: viewport?.clientHeight || 1,
  };
}

function applyModelCamera() {
  const diagram = $("model-diagram");
  if (!diagram) return;
  diagram.style.transform =
    "translate(" + modelPanX + "px, " + modelPanY + "px) scale(" + modelZoom + ")";
  updateModelMinimap();
}

function clampModelZoom(z: number): number {
  return Math.min(MODEL_ZOOM_MAX, Math.max(MODEL_ZOOM_MIN, z));
}

/** Zoom keeping the given viewport point fixed on the same world coordinate. */
function zoomModelAt(viewportX: number, viewportY: number, nextZoom: number) {
  const z = clampModelZoom(nextZoom);
  if (z === modelZoom) return;
  const worldX = (viewportX - modelPanX) / modelZoom;
  const worldY = (viewportY - modelPanY) / modelZoom;
  modelZoom = z;
  modelPanX = viewportX - worldX * modelZoom;
  modelPanY = viewportY - worldY * modelZoom;
  modelCameraFocused = Math.abs(modelZoom - 1) > 0.04 || Math.abs(modelPanX) > 2 || Math.abs(modelPanY) > 2;
  applyModelCamera();
}

function centerModelOnWorld(worldX: number, worldY: number, zoom?: number) {
  const { width, height } = modelViewportSize();
  if (typeof zoom === "number") modelZoom = clampModelZoom(zoom);
  modelPanX = width / 2 - worldX * modelZoom;
  modelPanY = height / 2 - worldY * modelZoom;
  modelCameraFocused = true;
  applyModelCamera();
}

function modelNodeWorldCenter(id: ModelTableId): { x: number; y: number } {
  const { width, height } = modelViewportSize();
  const positions = MODEL_LAYOUTS[modelLayout];
  const pos = positions[id] || { x: 50, y: 50 };
  return { x: (pos.x / 100) * width, y: (pos.y / 100) * height };
}

function fitModelCamera() {
  const { width, height } = modelViewportSize();
  if (width < 8 || height < 8) return;
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  MODEL_TABLES.forEach((table) => {
    const c = modelNodeWorldCenter(table.id);
    minX = Math.min(minX, c.x - MODEL_NODE_W / 2);
    maxX = Math.max(maxX, c.x + MODEL_NODE_W / 2);
    minY = Math.min(minY, c.y - MODEL_NODE_H / 2);
    maxY = Math.max(maxY, c.y + MODEL_NODE_H / 2);
  });
  const pad = 36;
  const bw = Math.max(80, maxX - minX + pad * 2);
  const bh = Math.max(80, maxY - minY + pad * 2);
  const scale = clampModelZoom(Math.min(width / bw, height / bh, 1.35));
  const cx = (minX + maxX) / 2;
  const cy = (minY + maxY) / 2;
  modelZoom = scale;
  modelPanX = width / 2 - cx * scale;
  modelPanY = height / 2 - cy * scale;
  modelCameraFocused = false;
  applyModelCamera();
}

function resetModelCamera() {
  modelZoom = 1;
  modelPanX = 0;
  modelPanY = 0;
  modelCameraFocused = false;
  applyModelCamera();
}

function updateModelMinimap() {
  const map = $("model-minimap");
  const world = $("model-minimap-world");
  const view = $("model-minimap-view");
  if (!map || !world || !view) return;
  const { width, height } = modelViewportSize();
  const mapW = world.clientWidth || map.clientWidth - 24;
  const mapH = world.clientHeight || map.clientHeight - 16;
  if (mapW < 4 || mapH < 4 || width < 4 || height < 4) return;

  const parts: string[] = [];
  MODEL_TABLES.forEach((table) => {
    const pos = MODEL_LAYOUTS[modelLayout][table.id];
    if (!pos) return;
    const selected = selectedModelTable === table.id;
    parts.push(
      '<span class="model-minimap-node' +
        (selected ? " is-selected" : "") +
        '" style="left:' +
        pos.x +
        "%;top:" +
        pos.y +
        '%"></span>',
    );
  });
  world.innerHTML = parts.join("");

  // Visible viewport rect in world space, mapped into minimap.
  const left = (-modelPanX) / modelZoom;
  const top = (-modelPanY) / modelZoom;
  const right = left + width / modelZoom;
  const bottom = top + height / modelZoom;
  const x = (left / width) * mapW;
  const y = (top / height) * mapH;
  const w = ((right - left) / width) * mapW;
  const h = ((bottom - top) / height) * mapH;
  const insetL = world.offsetLeft || 12;
  const insetT = world.offsetTop || 8;
  view.style.left = insetL + x + "px";
  view.style.top = insetT + y + "px";
  view.style.width = Math.max(10, w) + "px";
  view.style.height = Math.max(10, h) + "px";
}

function snapCameraFromMinimap(clientX: number, clientY: number) {
  const world = $("model-minimap-world");
  if (!world) return;
  const rect = world.getBoundingClientRect();
  if (rect.width < 4 || rect.height < 4) return;
  const nx = (clientX - rect.left) / rect.width;
  const ny = (clientY - rect.top) / rect.height;
  const { width, height } = modelViewportSize();
  centerModelOnWorld(nx * width, ny * height);
}

function wireModelStage() {
  const explorer = $("model-explorer");
  const toggle = $("model-explorer-toggle");
  toggle?.addEventListener("click", () => {
    if (!explorer || !toggle) return;
    const collapsed = explorer.classList.toggle("is-collapsed");
    toggle.setAttribute("aria-expanded", collapsed ? "false" : "true");
    toggle.textContent = collapsed ? "Show" : "Collapse";
    toggle.title = collapsed ? "Expand tables" : "Collapse tables";
    window.requestAnimationFrame(() => {
      drawModelEdges();
      updateModelMinimap();
    });
  });

  const search = $("model-table-search") as HTMLInputElement | null;
  search?.addEventListener("input", () => filterModelTables(search.value));

  document.querySelectorAll<HTMLButtonElement>(".model-table-list [data-table]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const table = btn.getAttribute("data-table") || "";
      if (isModelTable(table)) selectModelTable(table);
    });
  });

  document.querySelectorAll<HTMLButtonElement>(".model-node-select[data-table]").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const table = btn.getAttribute("data-table") || "";
      if (!isModelTable(table)) return;
      // Table click: highlight + relationships + bottom details — never expand fields.
      selectModelTable(table);
    });
  });
  document.querySelectorAll<HTMLButtonElement>("[data-table-expand]").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const table = btn.getAttribute("data-table-expand") || "";
      if (!isModelTable(table)) return;
      selectModelTable(table);
      toggleModelNodeOpen(table);
    });
  });

  $("model-edges")?.addEventListener("click", (e) => {
    const target = e.target as Element | null;
    const edgeId = target?.getAttribute?.("data-edge") || "";
    if (isModelEdge(edgeId)) {
      e.stopPropagation();
      hideRelationshipPropose();
      selectModelEdge(edgeId);
    }
  });

  $("model-diagram")?.addEventListener("click", (e) => {
    const target = e.target as HTMLElement | null;
    if (target && (target.closest(".model-node") || target.closest("[data-edge]"))) return;
    if (selectedModelEdge) clearModelEdgeSelection();
  });

  $("model-rel-close")?.addEventListener("click", () => {
    clearModelEdgeSelection();
    if (!selectedModelTable) selectModelTable("fact-sales");
  });
  $("model-rel-apply")?.addEventListener("click", () => applyRelationshipDraft());
  $("model-rel-cancel")?.addEventListener("click", () => cancelRelationshipDraft());

  const layout = $("model-layout") as HTMLSelectElement | null;
  layout?.addEventListener("change", () => {
    const value = layout.value;
    if (isModelLayout(value)) {
      applyModelLayout(value);
      fitModelCamera();
    }
  });

  $("model-fit")?.addEventListener("click", () => fitModelCamera());

  const viewport = $("model-viewport");
  viewport?.addEventListener(
    "wheel",
    (e) => {
      const target = e.target as HTMLElement | null;
      // Field-list wheel scrolls the list; zoom only over empty canvas / non-scrollable surface.
      if (target?.closest(".model-node-fields")) return;
      if (target?.closest(".model-minimap")) return;
      e.preventDefault();
      const rect = viewport.getBoundingClientRect();
      const vx = e.clientX - rect.left;
      const vy = e.clientY - rect.top;
      const factor = e.deltaY < 0 ? MODEL_ZOOM_STEP : 1 / MODEL_ZOOM_STEP;
      zoomModelAt(vx, vy, modelZoom * factor);
    },
    { passive: false },
  );

  viewport?.addEventListener("dblclick", (e) => {
    e.preventDefault();
    const target = e.target as HTMLElement | null;
    const node = target?.closest(".model-node") as HTMLElement | null;
    const rect = viewport.getBoundingClientRect();
    if (node) {
      const table = node.getAttribute("data-table") || "";
      if (isModelTable(table)) {
        selectModelTable(table);
        const c = modelNodeWorldCenter(table);
        centerModelOnWorld(c.x, c.y, Math.min(MODEL_ZOOM_MAX, Math.max(1.55, modelZoom * 1.35)));
        return;
      }
    }
    if (modelCameraFocused || modelZoom > 1.05) {
      fitModelCamera();
      return;
    }
    const worldX = (e.clientX - rect.left - modelPanX) / modelZoom;
    const worldY = (e.clientY - rect.top - modelPanY) / modelZoom;
    centerModelOnWorld(worldX, worldY, 1.7);
  });

  // Drag-pan on empty canvas (middle or primary on background).
  let panPointer: number | null = null;
  let panLastX = 0;
  let panLastY = 0;
  viewport?.addEventListener("pointerdown", (e) => {
    const target = e.target as HTMLElement | null;
    if (target?.closest(".model-node") || target?.closest("[data-edge]") || target?.closest(".model-minimap")) {
      return;
    }
    if (e.button !== 0 && e.button !== 1) return;
    panPointer = e.pointerId;
    panLastX = e.clientX;
    panLastY = e.clientY;
    viewport.classList.add("is-panning");
    try {
      window.getSelection()?.removeAllRanges();
    } catch {
      /* ignore */
    }
    viewport.setPointerCapture(e.pointerId);
  });
  viewport?.addEventListener("pointermove", (e) => {
    if (panPointer !== e.pointerId) return;
    modelPanX += e.clientX - panLastX;
    modelPanY += e.clientY - panLastY;
    panLastX = e.clientX;
    panLastY = e.clientY;
    modelCameraFocused = true;
    applyModelCamera();
    try {
      window.getSelection()?.removeAllRanges();
    } catch {
      /* ignore */
    }
  });
  const endPan = (e: PointerEvent) => {
    if (panPointer !== e.pointerId) return;
    panPointer = null;
    viewport?.classList.remove("is-panning");
  };
  viewport?.addEventListener("pointerup", endPan);
  viewport?.addEventListener("pointercancel", endPan);

  $("model-minimap")?.addEventListener("click", (e) => {
    snapCameraFromMinimap(e.clientX, e.clientY);
  });

  renderModelNodeFields();
  wireModelFieldDrag();
  applyModelLayout(modelLayout);
  if (selectedModelTable) selectModelTable(selectedModelTable);
  // Demo default: open Fact Sales fields so the dropdown + scroll affordance is visible.
  setModelNodeOpen("fact-sales", true);
  window.requestAnimationFrame(() => fitModelCamera());

  window.addEventListener("resize", () => {
    if (current === "model") {
      drawModelEdges();
      updateModelMinimap();
    }
  });
  document.addEventListener("rune:stage", ((e: CustomEvent) => {
    if (e.detail && e.detail.stage === "model") {
      window.requestAnimationFrame(() => {
        applyModelLayout(modelLayout);
        if (selectedModelEdge) selectModelEdge(selectedModelEdge);
        else if (selectedModelTable) selectModelTable(selectedModelTable);
        fitModelCamera();
      });
    }
  }) as EventListener);
}

type CodeCalcKind = "measure" | "column";
type CodeCalc = {
  id: string;
  kind: CodeCalcKind;
  name: string;
  table?: string;
  formula: string;
  ref: string;
};

/** Demo calc catalogs keyed by connected launch project id. */
const DEMO_CALCS_BY_PROJECT: Record<string, CodeCalc[]> = {
  "contoso-sales": [
    {
      id: "sales-amount",
      kind: "measure",
      name: "Sales Amount",
      formula: "Sales Amount =\nSUM ( 'Fact Sales'[Amount] )",
      ref: "[Sales Amount]",
    },
    {
      id: "cost-amount",
      kind: "measure",
      name: "Cost Amount",
      formula: "Cost Amount =\nSUM ( 'Fact Sales'[Cost] )",
      ref: "[Cost Amount]",
    },
    {
      id: "gross-margin",
      kind: "measure",
      name: "Gross Margin",
      formula: "Gross Margin =\n[Sales Amount] - [Cost Amount]",
      ref: "[Gross Margin]",
    },
    {
      id: "margin-pct",
      kind: "measure",
      name: "Margin %",
      formula: "Margin % =\nDIVIDE ( [Gross Margin], [Sales Amount] )",
      ref: "[Margin %]",
    },
    {
      id: "order-count",
      kind: "measure",
      name: "Order Count",
      formula: "Order Count =\nDISTINCTCOUNT ( 'Fact Sales'[OrderId] )",
      ref: "[Order Count]",
    },
    {
      id: "returns",
      kind: "measure",
      name: "Returns",
      formula: "Returns =\nCALCULATE ( SUM ( 'Fact Sales'[Amount] ), 'Fact Sales'[Amount] < 0 )",
      ref: "[Returns]",
    },
    {
      id: "quantity-sold",
      kind: "measure",
      name: "Quantity Sold",
      formula: "Quantity Sold =\nSUM ( 'Fact Sales'[Quantity] )",
      ref: "[Quantity Sold]",
    },
    {
      id: "discount-total",
      kind: "measure",
      name: "Discount Total",
      formula: "Discount Total =\nSUM ( 'Fact Sales'[DiscountAmount] )",
      ref: "[Discount Total]",
    },
    {
      id: "avg-unit-price",
      kind: "measure",
      name: "Average Unit Price",
      formula: "Average Unit Price =\nAVERAGE ( 'Fact Sales'[UnitPrice] )",
      ref: "[Average Unit Price]",
    },
    {
      id: "customer-count",
      kind: "measure",
      name: "Customer Count",
      formula: "Customer Count =\nDISTINCTCOUNT ( 'Fact Sales'[CustomerKey] )",
      ref: "[Customer Count]",
    },
    {
      id: "sales-ytd",
      kind: "measure",
      name: "Sales YTD",
      formula:
        "Sales YTD =\nTOTALYTD ( [Sales Amount], 'Dim Date'[Date] )",
      ref: "[Sales YTD]",
    },
    {
      id: "prior-year-sales",
      kind: "measure",
      name: "Prior Year Sales",
      formula:
        "Prior Year Sales =\nCALCULATE ( [Sales Amount], SAMEPERIODLASTYEAR ( 'Dim Date'[Date] ) )",
      ref: "[Prior Year Sales]",
    },
    {
      id: "fact-margin",
      kind: "column",
      name: "Margin",
      table: "Fact Sales",
      formula: "Margin =\n'Fact Sales'[Amount] - 'Fact Sales'[Cost]",
      ref: "'Fact Sales'[Margin]",
    },
    {
      id: "fact-line-total",
      kind: "column",
      name: "Line Total",
      table: "Fact Sales",
      formula: "Line Total =\n'Fact Sales'[Quantity] * 'Fact Sales'[UnitPrice]",
      ref: "'Fact Sales'[Line Total]",
    },
    {
      id: "dim-date-year",
      kind: "column",
      name: "Year",
      table: "Dim Date",
      formula: "Year =\nYEAR ( 'Dim Date'[Date] )",
      ref: "'Dim Date'[Year]",
    },
    {
      id: "dim-date-quarter",
      kind: "column",
      name: "Quarter Label",
      table: "Dim Date",
      formula: "Quarter Label =\n\"Q\" & 'Dim Date'[Quarter]",
      ref: "'Dim Date'[Quarter Label]",
    },
    {
      id: "dim-product-brand",
      kind: "column",
      name: "Brand",
      table: "Dim Product",
      formula: "Brand =\n'Dim Product'[Brand]",
      ref: "'Dim Product'[Brand]",
    },
    {
      id: "dim-product-category-path",
      kind: "column",
      name: "Category Path",
      table: "Dim Product",
      formula:
        "Category Path =\n'Dim Product'[Category] & \" > \" & 'Dim Product'[Subcategory]",
      ref: "'Dim Product'[Category Path]",
    },
  ],
  "throwaway-model": [
    {
      id: "throwaway-test-value",
      kind: "measure",
      name: "Test Value 2",
      formula: "Test Value 2 =\n7",
      ref: "[Test Value 2]",
    },
    {
      id: "throwaway-row-count",
      kind: "measure",
      name: "Row Count",
      formula: "Row Count =\nCOUNTROWS ( Fact )",
      ref: "[Row Count]",
    },
    {
      id: "throwaway-fact-flag",
      kind: "column",
      name: "Is Active",
      table: "Fact",
      formula: "Is Active =\nTRUE ()",
      ref: "Fact[Is Active]",
    },
  ],
};

function activeCodeCalcs(): CodeCalc[] {
  const id = selectedProjectId || "contoso-sales";
  if (!DEMO_CALCS_BY_PROJECT[id]) DEMO_CALCS_BY_PROJECT[id] = [];
  return DEMO_CALCS_BY_PROJECT[id];
}

/** Keep launch pick, band session-file select, and stage docks on one session file. */
function syncConnectedFile(opts?: { refreshCode?: boolean }) {
  const select = $("session-file") as HTMLSelectElement | null;
  if (select) {
    const projects = openProjects.length ? openProjects : DEMO_OPEN_PROJECTS;
    const ids = new Set(projects.map((p) => p.id));
    if (!selectedProjectId || !ids.has(selectedProjectId)) {
      selectedProjectId = projects[0]?.id || null;
    }
    select.replaceChildren();
    for (const project of projects) {
      const opt = document.createElement("option");
      opt.value = project.id;
      opt.textContent = project.name;
      select.appendChild(opt);
    }
    if (selectedProjectId) select.value = selectedProjectId;
  }
  syncConnectionChrome();
  syncExpandControl();
  if (opts?.refreshCode !== false) refreshCodeForConnectedFile();
}

function syncConnectionChrome() {
  const word = $("session-connection-word");
  const light = $("session-connection-light");
  const wrap = $("session-connection");
  const project = openProjects.find((p) => p.id === selectedProjectId) || null;
  if (wrap) wrap.classList.remove("is-switching");
  if (word) word.textContent = project ? "Connected" : "No file";
  if (light) {
    light.title = project ? "Connected · " + project.name : "No connected file";
  }
  syncModelFileBanner();
}

/** Contoso diagram is the only offline fixture — label Throwaway sessions honestly. */
function syncModelFileBanner() {
  const banner = $("model-file-banner");
  if (!banner) return;
  const throwaway = selectedProjectId === "throwaway-model";
  banner.hidden = !throwaway;
  banner.textContent = throwaway
    ? "Contoso demo diagram — Throwaway Model has no live Desktop inventory here. Schema shown is Contoso Sales."
    : "";
}

/** Full AI/session reset when the connected file changes. */
function connectSessionFile(projectId: string): boolean {
  const project = openProjects.find((p) => p.id === projectId) || null;
  if (!project) return false;
  const wrap = $("session-connection");
  const word = $("session-connection-word");
  if (wrap) wrap.classList.add("is-switching");
  if (word) word.textContent = "Connecting";

  selectedProjectId = project.id;
  // Fresh chat + clear stale stage context from the previous file.
  draftingNewCalc = false;
  pendingNewCalcMeta = {};
  newCalcAwait = "ready";
  openCodeCalcId = null;
  clearModelSelectionIfPresent();
  syncConnectedFile({ refreshCode: true });
  resetHistoryStageUi();
  void loadCanvasForFile(project.id);
  newChat();
  setStatus("Session · " + project.name);
  setPose("idle");
  document.dispatchEvent(
    new CustomEvent("rune:connected-file", { detail: { projectId: selectedProjectId, reset: true } }),
  );
  window.setTimeout(() => syncConnectionChrome(), 220);
  return true;
}

function clearModelSelectionIfPresent() {
  document.querySelectorAll(".model-node.is-selected").forEach((n) => n.classList.remove("is-selected"));
  document.querySelectorAll(".model-edge.is-selected, .model-edge.is-related").forEach((n) => {
    n.classList.remove("is-selected");
    n.classList.remove("is-related");
  });
  const strip = $("model-rel-strip");
  if (strip) strip.hidden = true;
}

function refreshCodeForConnectedFile() {
  const calcs = activeCodeCalcs();
  if (!openCodeCalcId || !calcs.some((c) => c.id === openCodeCalcId)) {
    openCodeCalcId = calcs[0]?.id || null;
  }
  renderCodeCalcs();
  if (openCodeCalcId) openCodeCalc(openCodeCalcId);
  else {
    codeHistObjectKey = historyObjectKeyForOpenCalc();
    updateCodeCalcTitle("New calculation");
    updateCodeCalcKind(null);
    renderCalcContext(null);
    renderInspectDocs(null);
    renderCodeInspectHistory();
    updateCodeResultStubs(null);
    setCodeDraftValue("", true);
  }
  const search = $("code-calc-search") as HTMLInputElement | null;
  if (search) filterCodeCalcs(search.value);
}

const CODE_RESULT_STUBS: Record<string, { prev: string; curr: string }> = {
  "sales-amount": { prev: "$1,248,310", curr: "$1,248,310" },
  "cost-amount": { prev: "$812,044", curr: "$812,044" },
  "gross-margin": { prev: "$436,266", curr: "$436,266" },
  "margin-pct": { prev: "34.9%", curr: "34.9%" },
  "order-count": { prev: "18,442", curr: "18,442" },
  returns: { prev: "-$12,480", curr: "-$12,480" },
  "quantity-sold": { prev: "94,210", curr: "94,210" },
  "discount-total": { prev: "$38,902", curr: "$38,902" },
  "avg-unit-price": { prev: "$42.18", curr: "$42.18" },
  "customer-count": { prev: "6,104", curr: "6,104" },
  "sales-ytd": { prev: "$418,220", curr: "$418,220" },
  "prior-year-sales": { prev: "$1,102,880", curr: "$1,102,880" },
  "fact-margin": { prev: "$42.15", curr: "$42.15" },
  "fact-line-total": { prev: "$126.45", curr: "$126.45" },
  "dim-date-year": { prev: "2024", curr: "2024" },
  "dim-date-quarter": { prev: "Q3", curr: "Q3" },
  "dim-product-brand": { prev: "Contoso", curr: "Contoso" },
  "dim-product-category-path": { prev: "Computers > Laptops", curr: "Computers > Laptops" },
  "throwaway-test-value": { prev: "7", curr: "7" },
  "throwaway-row-count": { prev: "120", curr: "120" },
  "throwaway-fact-flag": { prev: "TRUE", curr: "TRUE" },
};

type StandardsTone = "good" | "warning" | "bad";

let openCodeCalcId: string | null = "sales-amount";
let draftingNewCalc = false;
/** Kind / name / home table collected from chat while drafting a new calc. */
let pendingNewCalcMeta: { kind?: CodeCalcKind; name?: string; table?: string } = {};
/** What New Calc chat is waiting for next — avoids bare-name greed. */
type NewCalcAwait = "kind" | "name" | "table" | "ready";
let newCalcAwait: NewCalcAwait = "ready";
let codeHistory: string[] = [];
let codeHistoryIndex = -1;
let codeHistoryQuiet = false;
let codeHistoryTimer: number | null = null;
let codeNewCalcSerial = 0;
/** Baseline formula for Compare (opened/applied calc). */
let codeCompareBaseline = "";

/** Efficiency Phase 1 hook — local / hybrid / ai tags (ledger lives elsewhere). */
type ToolExecutionMode = "local" | "hybrid" | "ai";
type FormulaToolId =
  | "enforce-standards"
  | "comment-code"
  | "remove-comments"
  | "optimize"
  | "debug"
  | "document"
  | "compare"
  | "save-snippet";
type ToolInvocationRecord = {
  tool: FormulaToolId | string;
  mode: ToolExecutionMode;
  billed: boolean;
  path?: "deterministic" | "ai" | "storage";
  at: number;
  detail?: string;
};
const TOOL_INVOCATION_LOG: ToolInvocationRecord[] = [];
const TOOL_INVOCATION_LOG_MAX = 100;
const SNIPPET_STORAGE_KEY = "rune.dax-snippets";

function recordToolInvocation(
  tool: FormulaToolId | string,
  mode: ToolExecutionMode,
  opts?: { billed?: boolean; path?: ToolInvocationRecord["path"]; detail?: string },
) {
  const billed = opts?.billed ?? mode === "ai";
  const entry: ToolInvocationRecord = {
    tool,
    mode,
    billed,
    path: opts?.path,
    at: Date.now(),
    detail: opts?.detail,
  };
  TOOL_INVOCATION_LOG.push(entry);
  if (TOOL_INVOCATION_LOG.length > TOOL_INVOCATION_LOG_MAX) {
    TOOL_INVOCATION_LOG.splice(0, TOOL_INVOCATION_LOG.length - TOOL_INVOCATION_LOG_MAX);
  }
  document.dispatchEvent(
    new CustomEvent("rune:tool-invocation", {
      detail: { ...entry },
    }),
  );
}

function getToolInvocationLog(): ToolInvocationRecord[] {
  return TOOL_INVOCATION_LOG.slice();
}

function setFormulaToolActive(tool: FormulaToolId | null) {
  document.querySelectorAll<HTMLButtonElement>("[data-formula-tool]").forEach((btn) => {
    const id = btn.getAttribute("data-formula-tool");
    btn.classList.toggle("is-active", !!tool && id === tool);
  });
}

function captureCompareBaseline(formula: string) {
  codeCompareBaseline = formula;
}

function lineDiff(before: string, after: string): string {
  const a = before.replace(/\r\n/g, "\n").split("\n");
  const b = after.replace(/\r\n/g, "\n").split("\n");
  const max = Math.max(a.length, b.length);
  const lines: string[] = [];
  for (let i = 0; i < max; i += 1) {
    const left = a[i];
    const right = b[i];
    if (left === right) {
      if (left != null) lines.push("  " + left);
    } else {
      if (left != null) lines.push("- " + left);
      if (right != null) lines.push("+ " + right);
    }
  }
  return lines.join("\n") || "  (no differences)";
}

function renderCompareDiff(baseline: string, current: string) {
  const pre = $("code-compare-diff");
  const note = document.querySelector(".code-compare-note");
  if (pre) pre.textContent = lineDiff(baseline, current);
  if (note) {
    note.textContent =
      baseline === current
        ? "No changes vs opened/applied baseline."
        : "Original (opened/applied) vs current draft — local compare.";
  }
}

/** Strip line and block comments; leave calculation logic unchanged (demo-safe). */
function stripDaxComments(formula: string): string {
  let out = "";
  let i = 0;
  let inString = false;
  while (i < formula.length) {
    const ch = formula[i];
    const next = formula[i + 1];
    if (inString) {
      out += ch;
      if (ch === '"' && formula[i - 1] !== "\\") inString = false;
      i += 1;
      continue;
    }
    if (ch === '"') {
      inString = true;
      out += ch;
      i += 1;
      continue;
    }
    if (ch === "/" && next === "/") {
      while (i < formula.length && formula[i] !== "\n") i += 1;
      continue;
    }
    if (ch === "/" && next === "*") {
      i += 2;
      while (i < formula.length - 1 && !(formula[i] === "*" && formula[i + 1] === "/")) i += 1;
      i = Math.min(formula.length, i + 2);
      continue;
    }
    out += ch;
    i += 1;
  }
  return out.replace(/[ \t]+$/gm, "").replace(/\n{3,}/g, "\n\n").replace(/^\n+/, "");
}

function balanceIssues(formula: string): string[] {
  const issues: string[] = [];
  let paren = 0;
  let bracket = 0;
  let inString = false;
  for (let i = 0; i < formula.length; i += 1) {
    const ch = formula[i];
    if (ch === '"' && formula[i - 1] !== "\\") inString = !inString;
    if (inString) continue;
    if (ch === "(") paren += 1;
    else if (ch === ")") paren -= 1;
    else if (ch === "[") bracket += 1;
    else if (ch === "]") bracket -= 1;
    if (paren < 0) {
      issues.push("Unmatched closing parenthesis");
      paren = 0;
    }
    if (bracket < 0) {
      issues.push("Unmatched closing bracket");
      bracket = 0;
    }
  }
  if (paren > 0) issues.push("Unclosed parenthesis (" + paren + ")");
  if (bracket > 0) issues.push("Unclosed bracket (" + bracket + ")");
  if (inString) issues.push("Unterminated string literal");
  if (!formula.trim()) issues.push("Empty formula");
  return issues;
}

function staticOptimizeFindings(formula: string): string[] {
  const findings: string[] = [];
  if (/\//.test(formula) && !/DIVIDE\s*\(/i.test(formula)) {
    findings.push("Bare division — prefer DIVIDE (numerator, denominator).");
  }
  if (/SUM\s*\(\s*'[^']+'\s*\[[^\]]+\]\s*\)/i.test(formula)) {
    findings.push("Column SUM — consider SUMX ( table, expression ) when filters iterate rows.");
  }
  if (/CALCULATE\s*\([^)]*FILTER\s*\(\s*ALL\s*\(/i.test(formula)) {
    findings.push("CALCULATE + FILTER(ALL(...)) — check whether REMOVEFILTERS / ALL alone suffices.");
  }
  return findings;
}

function formulaToolPrompt(tool: FormulaToolId, formula: string): string {
  const body = formula.trim() || "(empty formula)";
  if (tool === "comment-code") {
    return (
      "Comment Code — add business-oriented comments that explain intent / why, not what the syntax does. " +
      "Never invent unverified business context: only use meaning established in the model, documentation, or my instructions. " +
      "If intent is unknown, ask me or omit rather than fabricate.\n\n" +
      "Bad (restates the code):\n" +
      "Sales Amount =\n// Sum the Amount column in the Fact Sales table\nSUM ( 'Fact Sales'[Amount] )\n\n" +
      "Good (verified business intent):\n" +
      "Sales Amount =\n// Revenue before operating costs, used as the basis for margin reporting.\nSUM ( 'Fact Sales'[Amount] )\n\n" +
      "Open formula:\n" +
      body
    );
  }
  if (tool === "document") {
    return (
      "Document this calculation with business, technical, and usage notes. " +
      "Do not invent business meaning you cannot establish from the model, docs, or my instructions.\n\n" +
      body
    );
  }
  if (tool === "enforce-standards") {
    return (
      "Enforce Contoso Code standards on this formula: naming, formatting, and prohibited patterns. " +
      "Prefer clear deterministic fixes; call out what still needs judgment.\n\n" +
      body
    );
  }
  if (tool === "optimize") {
    return (
      "Optimize this DAX for performance. Prefer known inefficient patterns and concrete rewrites.\n\n" +
      body
    );
  }
  if (tool === "debug") {
    return (
      "Debug this formula for syntax, filter context, and logical errors. " +
      "Deterministic syntax already looked clean — focus on semantic / context issues.\n\n" +
      body
    );
  }
  return body;
}

function routeFormulaToolToChat(tool: FormulaToolId, formula: string) {
  if (current !== "code") switchStage("code");
  sendChatMessage(formulaToolPrompt(tool, formula));
}

type SavedSnippet = {
  id: string;
  name: string;
  formula: string;
  savedAt: string;
  skillMeta?: { pending: boolean; note: string };
};

function loadSavedSnippets(): SavedSnippet[] {
  try {
    const raw = window.localStorage?.getItem(SNIPPET_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as SavedSnippet[]) : [];
  } catch {
    return [];
  }
}

function persistSavedSnippets(items: SavedSnippet[]) {
  try {
    window.localStorage?.setItem(SNIPPET_STORAGE_KEY, JSON.stringify(items));
    return true;
  } catch {
    return false;
  }
}

function runFormulaTool(tool: FormulaToolId) {
  const formula = getCodeDraft();
  setFormulaToolActive(tool);

  if (formulaToolWrites(tool) && !assertDemoWrite("use this toolbelt action")) {
    return;
  }

  if (tool === "remove-comments") {
    const next = stripDaxComments(formula);
    if (next === formula) {
      recordToolInvocation(tool, "local", {
        billed: false,
        path: "deterministic",
        detail: "no-comments",
      });
      appendBubble("assistant", "Remove Comments — nothing to strip. Local · No AI cost.");
      setStatus("No comments to remove");
      return;
    }
    setCodeDraft(next, { focus: true });
    recordToolInvocation(tool, "local", { billed: false, path: "deterministic" });
    recordCodePropertyHistory({
      title: openCodeCalcId
        ? activeCodeCalcs().find((c) => c.id === openCodeCalcId)?.name || "Formula"
        : "Formula draft",
      description: "Removed comments",
      kind: "property",
      source: "local",
      before: formula,
      after: next,
    });
    appendBubble("assistant", "Removed comments from the formula. Local · No AI cost.");
    setStatus("Comments removed");
    return;
  }

  if (tool === "compare") {
    const baseline =
      codeCompareBaseline ||
      activeCodeCalcs().find((c) => c.id === openCodeCalcId)?.formula ||
      formula;
    renderCompareDiff(baseline, formula);
    selectCodeDockTab("compare");
    recordToolInvocation(tool, "local", { billed: false, path: "deterministic" });
    appendBubble(
      "assistant",
      baseline === formula
        ? "Compare — draft matches the opened/applied baseline. Local · No AI cost."
        : "Compare — showing original vs current draft in the Compare dock. Local · No AI cost.",
    );
    setStatus("Compare (local)");
    return;
  }

  if (tool === "save-snippet") {
    const name = parseFormulaName(formula) || "Untitled snippet";
    const snippet: SavedSnippet = {
      id: "snip-" + Date.now().toString(36),
      name,
      formula,
      savedAt: new Date().toISOString(),
      skillMeta: {
        pending: true,
        note: "Optional AI skill metadata not requested — local save only.",
      },
    };
    const all = loadSavedSnippets();
    all.unshift(snippet);
    const ok = persistSavedSnippets(all.slice(0, 40));
    recordToolInvocation(tool, "local", {
      billed: false,
      path: "storage",
      detail: ok ? "saved" : "storage-failed",
    });
    appendBubble(
      "assistant",
      ok
        ? 'Saved snippet "' + name + '" locally (Rune skills metadata optional later). Local · No AI cost.'
        : "Could not write local snippet storage — draft unchanged. Local attempt · No AI cost.",
    );
    setStatus(ok ? "Snippet saved" : "Snippet save failed");
    return;
  }

  if (tool === "enforce-standards") {
    const scored = scoreCodeStandards(formula);
    refreshCodeStandards(formula);
    if (scored.tone === "good") {
      recordToolInvocation(tool, "hybrid", {
        billed: false,
        path: "deterministic",
        detail: scored.detail,
      });
      recordHistoryChange({
        objectKey: historyObjectKeyForOpenCalc(),
        title: openCalcTitle(),
        description: "Enforced formatting standards",
        kind: "standards",
        source: "local",
        status: "modified",
        diff: "  (no expression change)\n  Standards · " + scored.detail,
        properties: [{ name: "Standards", before: "unchecked", after: scored.detail }],
        validation: { tests: "Deterministic", standards: scored.detail },
      });
      appendBubble(
        "assistant",
        "Enforce Standards — deterministic checks look good (" +
          scored.detail +
          "). No AI call. Hybrid · deterministic path.",
      );
      setStatus("Standards OK (local)");
      return;
    }
    recordToolInvocation(tool, "hybrid", {
      billed: true,
      path: "ai",
      detail: scored.detail,
    });
    lastFormulaTouchSource = "ai";
    appendBubble(
      "assistant",
      "Enforce Standards — deterministic flags: " +
        scored.detail +
        ". Asking Rune for a standards pass (hybrid → AI).",
    );
    routeFormulaToolToChat(tool, formula);
    return;
  }

  if (tool === "optimize") {
    const findings = staticOptimizeFindings(formula);
    if (findings.length) {
      recordToolInvocation(tool, "hybrid", {
        billed: false,
        path: "deterministic",
        detail: findings.join("; "),
      });
      appendBubble(
        "assistant",
        "Optimize — static findings (no AI):\n• " +
          findings.join("\n• ") +
          "\nSay if you want me to apply a rewrite, or run Optimize again for a deeper AI pass.",
      );
      setStatus("Optimize (static)");
      return;
    }
    recordToolInvocation(tool, "hybrid", { billed: true, path: "ai", detail: "no-static-findings" });
    appendBubble(
      "assistant",
      "Optimize — no static pattern hits; escalating to Rune for a deeper pass (hybrid → AI).",
    );
    routeFormulaToolToChat(tool, formula);
    return;
  }

  if (tool === "debug") {
    const issues = balanceIssues(formula);
    if (issues.length) {
      recordToolInvocation(tool, "hybrid", {
        billed: false,
        path: "deterministic",
        detail: issues.join("; "),
      });
      appendBubble(
        "assistant",
        "Debug — syntax validation (no AI):\n• " + issues.join("\n• "),
      );
      setStatus("Debug (syntax)");
      return;
    }
    recordToolInvocation(tool, "hybrid", { billed: true, path: "ai", detail: "syntax-clean" });
    appendBubble(
      "assistant",
      "Debug — syntax validation clean; asking Rune about filter context and logic (hybrid → AI).",
    );
    routeFormulaToolToChat(tool, formula);
    return;
  }

  if (tool === "comment-code" || tool === "document") {
    recordToolInvocation(tool, "ai", { billed: true, path: "ai" });
    lastFormulaTouchSource = "ai";
    recordHistoryChange({
      objectKey: historyObjectKeyForOpenCalc(),
      title: openCalcTitle(),
      description: tool === "document" ? "Requested documentation" : "Requested code comments",
      kind: "documentation",
      source: "ai",
      status: "modified",
      diff: "  (AI documentation request — apply when Rune returns a draft)",
      properties: [{ name: "Tool", before: "—", after: tool }],
      validation: { tests: "Pending AI", standards: "—" },
    });
    routeFormulaToolToChat(tool, formula);
    return;
  }
}

function isFormulaToolId(value: string): value is FormulaToolId {
  return (
    value === "enforce-standards" ||
    value === "comment-code" ||
    value === "remove-comments" ||
    value === "optimize" ||
    value === "debug" ||
    value === "document" ||
    value === "compare" ||
    value === "save-snippet"
  );
}

const NEW_CALC_TABLE_ALIASES: Record<string, string> = {
  "fact sales": "Fact Sales",
  "fact-sales": "Fact Sales",
  factsales: "Fact Sales",
  "dim date": "Dim Date",
  "dim-date": "Dim Date",
  dimdate: "Dim Date",
  "dim product": "Dim Product",
  "dim-product": "Dim Product",
  dimproduct: "Dim Product",
};

const NEW_CALC_TABLE_TOKEN =
  "Fact\\s+Sales|Dim\\s+Date|Dim\\s+Product|fact-sales|dim-date|dim-product";
const NEW_CALC_KIND_TOKEN = "measure|calculated\\s*column|calc(?:ulated)?\\s*column|column";

function resolveNewCalcTable(raw: string): string | undefined {
  const key = raw.trim().toLowerCase().replace(/['"]/g, "");
  return NEW_CALC_TABLE_ALIASES[key];
}

function cleanNewCalcName(value: string): string {
  return value.trim().replace(/\s+/g, " ");
}

function refreshNewCalcAwait(): NewCalcAwait {
  if (!pendingNewCalcMeta.kind) newCalcAwait = "kind";
  else if (!pendingNewCalcMeta.name) newCalcAwait = "name";
  else if (pendingNewCalcMeta.kind === "column" && !pendingNewCalcMeta.table) newCalcAwait = "table";
  else newCalcAwait = "ready";
  return newCalcAwait;
}

function syncNewCalcDraftFormula() {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!draft || !draftingNewCalc) return;
  const name = pendingNewCalcMeta.name || "New Measure";
  const body = draft.value.includes("=") ? draft.value.split("=").slice(1).join("=").replace(/^\s*\n?/, "") : "";
  const next = name + " =\n" + (body || "");
  setCodeDraftValue(next, true);
  updateCodeCalcTitle(pendingNewCalcMeta.name ? "[" + pendingNewCalcMeta.name + "]" : "New calculation");
}

function parseNewCalcKind(raw: string): CodeCalcKind | undefined {
  const kindMatch =
    raw.match(new RegExp("\\b(?:kind|type)\\s*[:=]?\\s*(" + NEW_CALC_KIND_TOKEN + ")\\b", "i")) ||
    raw.match(new RegExp("^\\s*(" + NEW_CALC_KIND_TOKEN + ")\\b", "i")) ||
    raw.match(new RegExp("\\b(?:as|a)\\s+(" + NEW_CALC_KIND_TOKEN + ")\\b", "i"));
  if (!kindMatch) return undefined;
  return kindMatch[1].toLowerCase().includes("column") ? "column" : "measure";
}

function parseNewCalcTable(raw: string): string | undefined {
  const bare = resolveNewCalcTable(raw);
  if (bare) return bare;
  const tableMatch = raw.match(
    new RegExp("\\b(?:table|on|in)\\s*[:=]?\\s*[\"']?(" + NEW_CALC_TABLE_TOKEN + ")[\"']?", "i"),
  );
  return tableMatch ? resolveNewCalcTable(tableMatch[1]) : undefined;
}

function parseNewCalcExplicitName(raw: string): string | undefined {
  const nameStop = "(?=\\s*[\"']|\\s+(?:on|in|table)\\b|$)";
  const named = raw.match(
    new RegExp("\\b(?:named|called|name)\\b\\s*[:=]?\\s*[\"']?([A-Za-z_][\\w %]*?)" + nameStop, "i"),
  );
  if (named) return cleanNewCalcName(named[1]);
  const quoted = raw.match(/^["']([A-Za-z_][\w %]+)["']\s*$/);
  if (quoted) return cleanNewCalcName(quoted[1]);
  // kind + name [+ on table], but never treat “on …” as the name (kind+table-only replies).
  const compound = raw.match(
    new RegExp(
      "^\\s*(" +
        NEW_CALC_KIND_TOKEN +
        ")\\s+(?!on\\b|in\\b|table\\b)([A-Za-z_][\\w %]+?)(?:\\s+on\\s+(" +
        NEW_CALC_TABLE_TOKEN +
        "))?\\s*$",
      "i",
    ),
  );
  if (compound) return cleanNewCalcName(compound[2]);
  return undefined;
}

/**
 * Chip / starter prompts that must not become a New Calc bare name when
 * they flow through `sendChatMessage` (takeover, dock suggestions, AI actions).
 */
function reservedNewCalcChatPrompts(): string[] {
  const out: string[] = [];
  for (const s of TAKEOVER_STARTERS) out.push(s.prompt);
  for (const c of CHAT_ACTION_CARDS) out.push(c.prompt);
  for (const p of CHAT_SUGGESTION_PROMPTS) out.push(p);
  for (const p of CODE_AI_ACTION_PROMPTS) out.push(p);
  out.push(MAINTENANCE_PLAN_PROMPT);
  // Live chips on the page cover HTML drift and dynamically rendered cards.
  for (const el of document.querySelectorAll(
    "[data-suggestion], [data-ai-action], [data-chat-action], [data-ask-rune]",
  )) {
    for (const attr of ["data-suggestion", "data-ai-action", "data-chat-action", "data-ask-rune"] as const) {
      const value = el.getAttribute(attr);
      if (value && value.trim()) out.push(value.trim());
    }
  }
  return out;
}

/** Reserved chat phrases that must not become a New Calc bare name. */
function isReservedNewCalcChat(raw: string): boolean {
  const q = raw.trim().toLowerCase();
  if (!q) return true;
  if (isApplyChatIntent(q)) return true;
  if (reservedNewCalcChatPrompts().some((p) => p.toLowerCase() === q)) return true;
  // Formula toolbelt AI routes open with these fixed stems (plus the draft body).
  if (
    /^(optimize this dax|debug this formula|document this calculation|comment code|enforce contoso)\b/i.test(
      raw.trim(),
    )
  ) {
    return true;
  }
  if (/\bhighlight\b/.test(q) && /\bsum\b/.test(q)) return true;
  if ((/\brewrite\b/.test(q) || /\bchange\b/.test(q) || /\bconvert\b/.test(q)) && /\bsumx\b/.test(q)) return true;
  if (/^(?:set|put|use)\s+formula\s*(?:to|=)\s*/i.test(raw.trim())) return true;
  return false;
}

/**
 * While New Calc is open, bind kind / name / table from chat.
 * Small await state machine: bare values only fill the field we’re waiting for.
 */
function tryBindNewCalcChat(text: string): boolean {
  if (!draftingNewCalc) return false;
  const raw = text.trim();
  if (!raw) return false;
  if (isReservedNewCalcChat(raw)) return false;

  const awaiting = refreshNewCalcAwait();
  let matched = false;

  const table = parseNewCalcTable(raw);
  if (table) {
    // Bare Contoso table, or “… on Fact Sales”, or awaiting table.
    if (resolveNewCalcTable(raw) || /\b(?:table|on|in)\b/i.test(raw) || awaiting === "table") {
      pendingNewCalcMeta.table = table;
      matched = true;
    }
  }

  const kind = parseNewCalcKind(raw);
  if (kind) {
    pendingNewCalcMeta.kind = kind;
    matched = true;
  }

  const explicitName = parseNewCalcExplicitName(raw);
  if (explicitName) {
    pendingNewCalcMeta.name = explicitName;
    matched = true;
  } else if (
    !pendingNewCalcMeta.name &&
    !resolveNewCalcTable(raw) &&
    !new RegExp("^\\s*(?:" + NEW_CALC_KIND_TOKEN + ")\\s*$", "i").test(raw)
  ) {
    // Bare name (e.g. “Sales Amount”) only when name is still missing and the whole
    // reply is not a Contoso table / kind-only line. Demo formula + starters already ran.
    const bareName = raw.match(/^([A-Za-z_][\w %]+)$/);
    if (bareName && (awaiting === "name" || awaiting === "kind")) {
      pendingNewCalcMeta.name = cleanNewCalcName(bareName[1]);
      matched = true;
    }
  }

  if (!matched) return false;

  refreshNewCalcAwait();
  if (pendingNewCalcMeta.name) syncNewCalcDraftFormula();
  if (current !== "code") switchStage("code");

  const bits: string[] = [];
  if (pendingNewCalcMeta.kind) bits.push("kind " + pendingNewCalcMeta.kind);
  if (pendingNewCalcMeta.name) bits.push("name “" + pendingNewCalcMeta.name + "”");
  if (pendingNewCalcMeta.table) bits.push("table " + pendingNewCalcMeta.table);
  const need: string[] = [];
  if (!pendingNewCalcMeta.kind) need.push("a kind");
  if (!pendingNewCalcMeta.name) need.push("a name");
  if (pendingNewCalcMeta.kind === "column" && !pendingNewCalcMeta.table) need.push("a home table");
  appendBubble(
    "assistant",
    "Got it — " +
      bits.join(", ") +
      "." +
      (need.length ? " Still need " + need.join(" and ") + " before Apply." : " Hit Apply when the formula looks right."),
  );
  setStatus(need.length ? "New calc — still need " + need.join(" / ") : "New calc details set");
  setPose("casting");
  return true;
}

function calcDisplayName(calc: CodeCalc): string {
  if (calc.kind === "measure") return "[" + calc.name + "]";
  return "'" + (calc.table || "Table") + "'[" + calc.name + "]";
}

function updateCodeCalcTitle(text: string) {
  const title = $("code-calc-title");
  if (title) title.textContent = text;
}

function updateCodeCalcKind(kind?: CodeCalcKind | null) {
  const badge = $("code-calc-kind");
  if (!badge) return;
  if (!kind) {
    badge.textContent = "Draft";
    return;
  }
  badge.textContent = kind === "measure" ? "Measure" : "Column";
}

type CalcContextStub = {
  table: string;
  dtype: string;
  format: string;
  usedBy: number;
  dependsOn: number;
  similar: number;
};

const CALC_CONTEXT_STUBS: Record<string, CalcContextStub> = {
  "sales-amount": {
    table: "Fact Sales",
    dtype: "Decimal number",
    format: "Currency ($)",
    usedBy: 5,
    dependsOn: 0,
    similar: 2,
  },
  "cost-amount": {
    table: "Fact Sales",
    dtype: "Decimal number",
    format: "Currency ($)",
    usedBy: 3,
    dependsOn: 0,
    similar: 2,
  },
  "margin-pct": {
    table: "Fact Sales",
    dtype: "Decimal number",
    format: "Percentage",
    usedBy: 2,
    dependsOn: 2,
    similar: 1,
  },
  "order-count": {
    table: "Fact Sales",
    dtype: "Whole number",
    format: "General",
    usedBy: 4,
    dependsOn: 0,
    similar: 1,
  },
  "fact-margin": {
    table: "Fact Sales",
    dtype: "Decimal number",
    format: "Currency ($)",
    usedBy: 1,
    dependsOn: 2,
    similar: 2,
  },
  "dim-date-year": {
    table: "Dim Date",
    dtype: "Whole number",
    format: "General",
    usedBy: 6,
    dependsOn: 1,
    similar: 0,
  },
  "dim-product-brand": {
    table: "Dim Product",
    dtype: "Text",
    format: "General",
    usedBy: 3,
    dependsOn: 1,
    similar: 0,
  },
};

function renderCalcContext(calc: CodeCalc | null) {
  const stub =
    (calc && CALC_CONTEXT_STUBS[calc.id]) ||
    (calc
      ? {
          table: calc.table || (calc.kind === "measure" ? "Model" : "—"),
          dtype: calc.kind === "measure" ? "Decimal number" : "Text",
          format: "General",
          usedBy: 0,
          dependsOn: 0,
          similar: 0,
        }
      : {
          table: "—",
          dtype: "—",
          format: "—",
          usedBy: 0,
          dependsOn: 0,
          similar: 0,
        });
  const set = (id: string, value: string) => {
    const el = $(id);
    if (el) el.textContent = value;
  };
  set("ctx-table", stub.table);
  set("ctx-dtype", stub.dtype);
  set("ctx-format", stub.format);
  set("ctx-used-by", String(stub.usedBy));
  set("ctx-depends-on", String(stub.dependsOn));
  set("ctx-similar", String(stub.similar));
  set("ctx-related-count", "(" + String(3) + ")");
}

type InspectorTab =
  | "results"
  | "deps"
  | "perf"
  | "standards"
  | "tests"
  | "docs"
  | "history";

const INSPECTOR_TABS: InspectorTab[] = [
  "results",
  "deps",
  "perf",
  "standards",
  "tests",
  "docs",
  "history",
];

function selectInspectorTab(tab: InspectorTab) {
  document.querySelectorAll<HTMLButtonElement>("[data-inspector-tab]").forEach((btn) => {
    const id = btn.getAttribute("data-inspector-tab") || "";
    btn.setAttribute("aria-selected", id === tab ? "true" : "false");
  });
  for (const id of INSPECTOR_TABS) {
    const panel = $("inspector-panel-" + id);
    if (panel) panel.hidden = id !== tab;
  }
  if (tab === "history") renderCodeInspectHistory();
}

/* ---- History stage + Code inspect History (live ledger + Contoso seed) --- */
let historySourceFilter: SourceFilter = "all";
let historySearchQuery = "";
let selectedHistoryChangeId: string | null = null;
let historyInspectorTab: "changes" | "impact" | "validation" | "details" = "changes";
let codeHistObjectKey = "measure:sales-amount";
/** Last AI/local touch on the formula — colors Apply source when chat/tools drove the draft. */
let lastFormulaTouchSource: "manual" | "ai" | "local" = "manual";

function historyObjectKeyForOpenCalc(): string {
  const calc = activeCodeCalcs().find((c) => c.id === openCodeCalcId);
  return historyObjectKeyForCalc(calc || null);
}

function openCalcTitle(): string {
  const calc = activeCodeCalcs().find((c) => c.id === openCodeCalcId);
  return calc ? calc.name : "Formula draft";
}

function recordCodePropertyHistory(opts: {
  title: string;
  description: string;
  kind: HistoryRecordInput["kind"];
  source: HistoryRecordInput["source"];
  before: string;
  after: string;
}) {
  recordHistoryChange({
    objectKey: historyObjectKeyForOpenCalc(),
    title: opts.title,
    description: opts.description,
    kind: opts.kind,
    source: opts.source,
    status: "modified",
    diff: buildExpressionDiff(opts.before, opts.after),
    properties: [{ name: "Expression", before: opts.before.slice(0, 80), after: opts.after.slice(0, 80) }],
    validation: { tests: "Not run offline", standards: "—" },
  });
}

function installHistoryPersistBridge() {
  setHistoryPersistBridge({
    load: async (fileKey) => {
      const api = (window as any).pywebview && (window as any).pywebview.api;
      if (api && typeof api.history_load === "function") {
        const result = await Promise.resolve(api.history_load(fileKey));
        if (result && result.ok && Array.isArray(result.changes)) {
          return result.changes as HistoryChange[];
        }
        return [];
      }
      return null;
    },
    save: async (fileKey, changes) => {
      const api = (window as any).pywebview && (window as any).pywebview.api;
      if (api && typeof api.history_save === "function") {
        const result = await Promise.resolve(api.history_save(fileKey, changes));
        return !!(result && result.ok);
      }
      return false;
    },
  });
}

async function undoViaBridge(changeId: string, forceDrift = false): Promise<Record<string, unknown>> {
  const api = (window as any).pywebview && (window as any).pywebview.api;
  if (!api || typeof api.undo !== "function") {
    return { ok: false, reason: "undo bridge not available" };
  }
  const result = await Promise.resolve(api.undo(changeId, forceDrift));
  if (result && result.ok) {
    const prior = findChange(changeId);
    recordHistoryChange({
      objectKey: prior?.objectKey || "restore:" + changeId,
      title: prior?.title || changeId,
      description: "Previous version restored",
      kind: "restore",
      source: "restore",
      status: "modified",
      diff: prior?.changes.diff || `↺ restored ${changeId}`,
      properties: [{ name: "Restored change", before: changeId, after: "reverted" }],
      detailsExtra: { restoredChangeId: changeId },
      validation: { tests: "Undo bridge", standards: "—" },
    });
  }
  return result && typeof result === "object" ? result : { ok: false, reason: "unexpected undo result" };
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderInspectorPayload(
  change: HistoryChange,
  tab: "changes" | "impact" | "validation" | "details",
): string {
  if (tab === "changes") {
    const rows = change.changes.properties
      .map(
        (p) =>
          `<tr><td>${escapeHtml(p.name)}</td><td>${escapeHtml(p.before)}</td><td>${escapeHtml(p.after)}</td></tr>`,
      )
      .join("");
    return (
      `<pre class="history-diff">${escapeHtml(change.changes.diff)}</pre>` +
      `<table class="history-prop-table"><thead><tr><th>Property</th><th>Before</th><th>After</th></tr></thead><tbody>${rows}</tbody></table>`
    );
  }
  if (tab === "impact") {
    const dep = change.impact.dependsOn.map((x) => `<li>${escapeHtml(x)}</li>`).join("") || "<li class='muted'>None</li>";
    const aff = change.impact.affected.map((x) => `<li>${escapeHtml(x)}</li>`).join("") || "<li class='muted'>None recorded</li>";
    return `<p><strong>Depends on</strong></p><ul>${dep}</ul><p><strong>Affected</strong></p><ul>${aff}</ul>`;
  }
  if (tab === "validation") {
    return (
      `<p><strong>Previous result</strong> · ${escapeHtml(change.validation.previousResult || "—")}</p>` +
      `<p><strong>Current result</strong> · ${escapeHtml(change.validation.currentResult || "—")}</p>` +
      `<p><strong>Tests</strong> · ${escapeHtml(change.validation.tests)}</p>` +
      `<p><strong>Standards</strong> · ${escapeHtml(change.validation.standards)}</p>`
    );
  }
  const extras = Object.entries(change.detailsExtra)
    .map(([k, v]) => `<div><dt>${escapeHtml(k)}</dt><dd>${escapeHtml(v)}</dd></div>`)
    .join("");
  return (
    `<dl class="code-calc-context-grid">` +
    `<div><dt>Timestamp</dt><dd>${escapeHtml(formatHistoryShortDate(change.at) + " · " + formatHistoryTime(change.at))}</dd></div>` +
    `<div><dt>Author</dt><dd>${escapeHtml(change.author)}</dd></div>` +
    `<div><dt>Source</dt><dd>${escapeHtml(change.sourceLabel)}</dd></div>` +
    `<div><dt>Description</dt><dd>${escapeHtml(change.description)}</dd></div>` +
    extras +
    `</dl>`
  );
}

function renderHistoryLog() {
  const list = $("history-log-list");
  const empty = $("history-log-empty");
  if (!list) return;
  const filtered = filterChanges(historySearchQuery, historySourceFilter);
  if (empty) empty.hidden = filtered.length > 0;
  if (!filtered.length) {
    list.innerHTML = "";
    return;
  }
  const groups = groupChangesByDay(filtered);
  list.innerHTML = groups
    .map((g) => {
      const cards = g.items
        .map((c) => {
          const selected = c.id === selectedHistoryChangeId ? " is-selected" : "";
          const st =
            c.status === "created" ? " is-created" : c.status === "deleted" ? " is-deleted" : "";
          return (
            `<button type="button" class="history-card${selected}" data-history-id="${escapeHtml(c.id)}">` +
            `<span class="history-card-icon" aria-hidden="true">${kindGlyph(c.kind)}</span>` +
            `<span class="history-card-body">` +
            `<span class="history-card-title">${escapeHtml(c.title)}</span>` +
            `<span class="history-card-desc">${escapeHtml(c.description)}</span>` +
            `<span class="history-card-meta">v${c.version} · ${escapeHtml(c.sourceLabel)}</span>` +
            `</span>` +
            `<span class="history-card-aside">` +
            `<span class="history-card-time">${escapeHtml(formatHistoryTime(c.at))}</span>` +
            `<span class="history-card-status${st}">${escapeHtml(statusLabel(c.status))}</span>` +
            `</span></button>`
          );
        })
        .join("");
      return `<section class="history-day"><h3 class="history-day-label">${escapeHtml(g.label)}</h3>${cards}</section>`;
    })
    .join("");
}

function renderHistoryVersions(objectKey: string, title: string) {
  const wrap = $("history-versions");
  const list = $("history-versions-list");
  const titleEl = $("history-versions-title");
  const sub = $("history-versions-sub");
  const versions = versionsForObject(objectKey);
  if (!wrap || !list) return;
  if (!versions.length) {
    wrap.hidden = true;
    return;
  }
  wrap.hidden = false;
  if (titleEl) titleEl.textContent = title;
  if (sub) sub.textContent = `Version history · ${versions.length} revisions`;
  list.innerHTML = versions
    .map((v) => {
      const cls =
        (v.current ? " is-current" : "") + (v.checkpoint ? " is-checkpoint" : "");
      const badge = v.current ? `<span class="history-current-badge">Current</span>` : "";
      return (
        `<li class="history-version-item${cls}">` +
        `<span class="history-version-node" aria-hidden="true"></span>` +
        `<div class="history-version-title">v${v.version} — ${escapeHtml(v.title)}${badge}</div>` +
        `<p class="history-version-meta">${escapeHtml(formatHistoryShortDate(v.at))} · ${escapeHtml(v.sourceLabel)} · ${escapeHtml(v.kindLabel)}</p>` +
        `</li>`
      );
    })
    .join("");
}

function selectHistoryChange(id: string | null) {
  selectedHistoryChangeId = id;
  const empty = $("history-side-empty");
  const inspector = $("history-inspector");
  const change = id ? findChange(id) : undefined;
  if (!change) {
    if (empty) empty.hidden = false;
    if (inspector) inspector.hidden = true;
    $("history-versions") && (($("history-versions") as HTMLElement).hidden = true);
    renderHistoryLog();
    return;
  }
  if (empty) empty.hidden = true;
  if (inspector) inspector.hidden = false;
  const title = $("history-inspector-title");
  const sub = $("history-inspector-sub");
  if (title) title.textContent = change.title;
  if (sub) {
    sub.textContent = `v${change.version} · ${change.sourceLabel} · ${statusLabel(change.status)}`;
  }
  selectHistoryInspectorTab(historyInspectorTab);
  renderHistoryVersions(change.objectKey, change.title);
  renderHistoryLog();
}

function selectHistoryInspectorTab(tab: "changes" | "impact" | "validation" | "details") {
  historyInspectorTab = tab;
  document.querySelectorAll<HTMLButtonElement>("[data-hist-tab]").forEach((btn) => {
    const id = btn.getAttribute("data-hist-tab");
    btn.setAttribute("aria-selected", id === tab ? "true" : "false");
  });
  for (const id of ["changes", "impact", "validation", "details"] as const) {
    const panel = $("hist-panel-" + id);
    if (!panel) continue;
    panel.hidden = id !== tab;
    if (id === tab && selectedHistoryChangeId) {
      const change = findChange(selectedHistoryChangeId);
      panel.innerHTML = change ? renderInspectorPayload(change, tab) : "";
    }
  }
}

/** Deep-link from Code inspect History into the full History stage. */
function openHistoryStageForChange(changeId: string | null) {
  const fallback =
    changesForObject(codeHistObjectKey)[0]?.id || DEMO_HISTORY_CHANGES[0]?.id || null;
  const id = changeId && findChange(changeId) ? changeId : fallback;
  if (id) selectHistoryChange(id);
  if (takeover) exitTakeover();
  switchStage("history");
  setStatus(id ? `History · ${id}` : "Stage: History");
  return id;
}

function renderCodeInspectHistory() {
  const list = $("inspect-history-list");
  const lead = $("inspect-history-lead");
  if (!list) return;
  const versions = versionsForObject(codeHistObjectKey);
  if (lead) {
    const seedNote = isShowingHistorySeed() ? " · Contoso seed" : " · live ledger";
    lead.textContent =
      openCalcTitle() +
      " · versions preview · open a revision in the History stage" +
      seedNote;
  }
  list.innerHTML = versions
    .map((v) => {
      const changeId = v.changeId || "";
      const openId = changeId || changesForObject(codeHistObjectKey)[0]?.id || "";
      const badge = v.current
        ? `<span class="history-current-badge">Current</span>`
        : v.checkpoint
          ? `<span class="inspect-history-chip">Checkpoint</span>`
          : "";
      return (
        `<li class="inspect-history-item">` +
        `<div class="inspect-history-node" aria-hidden="true"></div>` +
        `<div class="inspect-history-body">` +
        `<strong>v${v.version} — ${escapeHtml(v.title)}${badge}</strong>` +
        `<p class="muted">${escapeHtml(formatHistoryShortDate(v.at))} · ${escapeHtml(v.sourceLabel)} · ${escapeHtml(v.kindLabel)}</p>` +
        `<button type="button" class="inspect-history-open-row" data-open-history="${escapeHtml(openId)}">Open in History</button>` +
        `</div></li>`
      );
    })
    .join("");
}

function refreshHistoryViews() {
  const ledger = getLedgerChanges();
  if (
    selectedHistoryChangeId &&
    !ledger.some((c) => c.id === selectedHistoryChangeId)
  ) {
    selectedHistoryChangeId = ledger[0]?.id || null;
  }
  if (!selectedHistoryChangeId && ledger[0]) {
    selectedHistoryChangeId = ledger[0].id;
  }
  selectHistoryChange(selectedHistoryChangeId);
  renderCodeInspectHistory();
}

async function loadHistoryForConnectedFile(fileKey?: string | null) {
  const key = (fileKey || selectedProjectId || "default").trim() || "default";
  codeHistObjectKey = codeHistObjectKey || "measure:sales-amount";
  await loadHistoryForFile(key);
  refreshHistoryViews();
}

function resetHistoryStageUi() {
  historySearchQuery = "";
  historySourceFilter = "all";
  historyInspectorTab = "changes";
  const search = $("history-search") as HTMLInputElement | null;
  if (search) search.value = "";
  document.querySelectorAll<HTMLButtonElement>("[data-history-filter]").forEach((btn) => {
    const id = (btn.getAttribute("data-history-filter") || "all") as SourceFilter;
    const on = id === historySourceFilter;
    btn.classList.toggle("is-active", on);
    btn.setAttribute("aria-pressed", on ? "true" : "false");
  });
  void loadHistoryForConnectedFile(selectedProjectId);
}

function wireHistoryStage() {
  installHistoryPersistBridge();
  onHistoryLedgerChange(() => refreshHistoryViews());
  resetHistoryStageUi();

  $("history-search")?.addEventListener("input", (e) => {
    historySearchQuery = (e.target as HTMLInputElement).value;
    renderHistoryLog();
  });

  document.querySelectorAll<HTMLButtonElement>("[data-history-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = (btn.getAttribute("data-history-filter") || "all") as SourceFilter;
      historySourceFilter = id;
      document.querySelectorAll<HTMLButtonElement>("[data-history-filter]").forEach((b) => {
        const match = b.getAttribute("data-history-filter") === id;
        b.classList.toggle("is-active", match);
        b.setAttribute("aria-pressed", match ? "true" : "false");
      });
      renderHistoryLog();
    });
  });

  $("history-log-list")?.addEventListener("click", (e) => {
    const card = (e.target as HTMLElement | null)?.closest("[data-history-id]") as HTMLElement | null;
    const id = card?.getAttribute("data-history-id");
    if (id) selectHistoryChange(id);
  });

  document.querySelectorAll<HTMLButtonElement>("[data-hist-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.getAttribute("data-hist-tab");
      if (tab === "changes" || tab === "impact" || tab === "validation" || tab === "details") {
        selectHistoryInspectorTab(tab);
      }
    });
  });

  $("history-export")?.addEventListener("click", () => {
    setStatus("Export stub — Contoso change log stays local");
  });
  $("history-filter-more")?.addEventListener("click", () => {
    setStatus("More filters stub — use All / Manual / AI / Local chips");
  });

  $("inspect-history-list")?.addEventListener("click", (e) => {
    const btn = (e.target as HTMLElement | null)?.closest(
      "[data-open-history]",
    ) as HTMLButtonElement | null;
    if (!btn) return;
    const id = btn.getAttribute("data-open-history") || "";
    openHistoryStageForChange(id || null);
  });
}

type InspectDocs = { business: string; technical: string; usage: string };

const CALC_DOCS_STUBS: Record<string, InspectDocs> = {
  "sales-amount": {
    business: "Total recognized sales across the applicable filter context.",
    technical: "Aggregates the Amount column from the Fact Sales table using SUM.",
    usage:
      "Respects active relationships and report filter context. Returns blank when no applicable rows exist.",
  },
  "cost-amount": {
    business: "Total product cost for sales in the active filter context.",
    technical: "SUM of 'Fact Sales'[Cost].",
    usage: "Pair with Sales Amount for margin analysis; blank when no rows match.",
  },
  "margin-pct": {
    business: "Gross margin as a share of sales.",
    technical: "DIVIDE ( [Sales Amount] - [Cost Amount], [Sales Amount] ).",
    usage: "Prefer DIVIDE over / so divide-by-zero stays blank.",
  },
};

const DEFAULT_DOCS: InspectDocs = {
  business: "Stub business meaning for the open calculation.",
  technical: "Stub technical definition derived from the formula box.",
  usage: "Stub usage notes — Contoso demo only.",
};

function renderInspectDocs(calc: CodeCalc | null) {
  const docs = (calc && CALC_DOCS_STUBS[calc.id]) || DEFAULT_DOCS;
  const set = (id: string, value: string) => {
    const el = $(id);
    if (el) el.textContent = value;
  };
  set("docs-business", docs.business);
  set("docs-technical", docs.technical);
  set("docs-usage", docs.usage);
}

function parseCurrencyStub(text: string): number | null {
  const cleaned = text.replace(/·.*$/, "").replace(/[^0-9.-]/g, "");
  if (!cleaned) return null;
  const n = Number(cleaned);
  return Number.isFinite(n) ? n : null;
}

function formatCurrencyDelta(prev: number, curr: number): string {
  const delta = curr - prev;
  const pct = prev === 0 ? 0 : (delta / prev) * 100;
  const sign = delta >= 0 ? "+" : "−";
  const abs = Math.abs(delta).toLocaleString("en-US");
  return sign + "$" + abs + " (" + sign + Math.abs(pct).toFixed(2) + "%)";
}

function renderInspectResultMeta(gated: boolean) {
  const delta = $("code-result-delta");
  const timing = $("code-result-timing");
  const filter = $("code-result-filter");
  if (filter) filter.textContent = "Filter context: All dates · All products";
  if (gated) {
    if (delta) {
      delta.hidden = true;
      delta.textContent = "";
    }
    if (timing) timing.textContent = "—";
    return;
  }
  const prevText = $("code-result-prev")?.textContent || "";
  const currText = $("code-result-curr")?.textContent || "";
  const prev = parseCurrencyStub(prevText);
  const curr = parseCurrencyStub(currText);
  if (delta) {
    if (prev != null && curr != null && prev !== curr) {
      delta.hidden = false;
      delta.textContent = formatCurrencyDelta(prev, curr);
      delta.classList.toggle("is-down", curr < prev);
    } else if (prev != null && curr != null) {
      delta.hidden = false;
      delta.textContent = "$0 (0.00%)";
      delta.classList.remove("is-down");
    } else {
      delta.hidden = true;
      delta.textContent = "";
    }
  }
  if (timing) timing.textContent = "42 ms";
}

function copyCurrentResult() {
  const curr = $("code-result-curr");
  const text = curr ? curr.textContent || "" : "";
  if (!text) return;
  const nav = navigator as any;
  if (nav.clipboard && typeof nav.clipboard.writeText === "function") {
    nav.clipboard.writeText(text).then(
      () => setStatus("Copied current result"),
      () => setStatus("Copy failed"),
    );
  } else {
    setStatus("Clipboard unavailable — select the result and copy");
  }
}

function copyCodeDraft() {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!draft) return;
  const text = draft.value;
  const nav = navigator as any;
  if (nav.clipboard && typeof nav.clipboard.writeText === "function") {
    nav.clipboard.writeText(text).then(
      () => setStatus("Copied formula"),
      () => setStatus("Copy failed — select and copy manually"),
    );
  } else {
    draft.select();
    setStatus("Select and copy (clipboard API unavailable on file://)");
  }
}

function syncCodeHistoryButtons() {
  const undo = $("code-undo") as HTMLButtonElement | null;
  const redo = $("code-redo") as HTMLButtonElement | null;
  if (undo) undo.disabled = codeHistoryIndex <= 0;
  if (redo) redo.disabled = codeHistoryIndex < 0 || codeHistoryIndex >= codeHistory.length - 1;
}

function setCodeDraftValue(value: string, recordHistory: boolean) {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!draft) return;
  codeHistoryQuiet = true;
  draft.value = value;
  codeHistoryQuiet = false;
  if (recordHistory) pushCodeHistory(value);
  refreshCodeStandards(value);
  syncCodeHistoryButtons();
}

/** Public: Rune / shell inject or replace the formula editor text (undo-coherent). */
function setCodeDraft(value: string, opts?: { selectAll?: boolean; focus?: boolean }) {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!draft) return false;
  if (current !== "code") switchStage("code");
  setCodeDraftValue(String(value ?? ""), true);
  if (opts?.focus !== false) draft.focus();
  if (opts?.selectAll) {
    draft.setSelectionRange(0, draft.value.length);
  } else {
    const end = draft.value.length;
    draft.setSelectionRange(end, end);
  }
  flashCodeDraft();
  return true;
}

function getCodeDraft(): string {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  return draft ? draft.value : "";
}

function flashCodeDraft() {
  const pane = document.querySelector(".code-editor-pane");
  if (!pane) return;
  pane.classList.remove("is-rune-flash");
  void (pane as HTMLElement).offsetWidth;
  pane.classList.add("is-rune-flash");
}

/** Public: select/highlight a character range in the formula box. */
function selectCodeRange(start: number, end?: number) {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!draft) return false;
  if (current !== "code") switchStage("code");
  const len = draft.value.length;
  const a = Math.max(0, Math.min(len, Math.floor(start)));
  const b = Math.max(a, Math.min(len, Math.floor(end == null ? a : end)));
  draft.focus();
  draft.setSelectionRange(a, b);
  flashCodeDraft();
  return true;
}

/** Public: find needle (case-insensitive) and select first match. */
function highlightCodeText(needle: string) {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!draft || !needle) return false;
  const hay = draft.value;
  const idx = hay.toLowerCase().indexOf(String(needle).toLowerCase());
  if (idx < 0) return false;
  return selectCodeRange(idx, idx + needle.length);
}

function rewriteSalesAmountToSumx(formula: string): string | null {
  const next = formula.replace(
    /SUM\s*\(\s*('Fact Sales')\s*\[\s*Amount\s*\]\s*\)/i,
    "SUMX ( $1, $1[Amount] )",
  );
  if (next === formula) {
    const loose = formula.replace(/SUM\s*\(/i, "SUMX ( ");
    return loose === formula ? null : loose;
  }
  return next;
}

function pushCodeHistory(value: string) {
  if (codeHistoryIndex >= 0 && codeHistory[codeHistoryIndex] === value) {
    syncCodeHistoryButtons();
    return;
  }
  codeHistory = codeHistory.slice(0, codeHistoryIndex + 1);
  codeHistory.push(value);
  if (codeHistory.length > 40) {
    codeHistory = codeHistory.slice(codeHistory.length - 40);
  }
  codeHistoryIndex = codeHistory.length - 1;
  syncCodeHistoryButtons();
}

function undoCodeDraft() {
  if (codeHistoryIndex <= 0) return;
  codeHistoryIndex -= 1;
  setCodeDraftValue(codeHistory[codeHistoryIndex], false);
  setStatus("Undo");
}

function redoCodeDraft() {
  if (codeHistoryIndex >= codeHistory.length - 1) return;
  codeHistoryIndex += 1;
  setCodeDraftValue(codeHistory[codeHistoryIndex], false);
  setStatus("Redo");
}

/** Demo Contoso Standards score for the open formula. */
function scoreCodeStandards(formula: string): { tone: StandardsTone; detail: string } {
  const text = formula.trim();
  if (!text) return { tone: "bad", detail: "Empty formula" };
  let score = 0;
  const notes: string[] = [];
  if (/=/.test(text)) {
    score += 1;
  } else {
    notes.push("missing name =");
  }
  if (/'[A-Za-z][^']*'\[[^\]]+\]/.test(text) || /\[[^\]]+\]/.test(text)) {
    score += 1;
  } else {
    notes.push("no field refs");
  }
  if (/\//.test(text) && !/DIVIDE\s*\(/i.test(text)) {
    score -= 1;
    notes.push("prefer DIVIDE");
  }
  if (/DIVIDE\s*\(/i.test(text) || /SUM(?:X)?\s*\(/i.test(text) || /DISTINCTCOUNT\s*\(/i.test(text)) {
    score += 1;
  }
  if (/\bEVALUATE\b/i.test(text) || /\bDEFINE\b/i.test(text)) {
    score -= 2;
    notes.push("query script in measure box");
  }
  if (score >= 2) return { tone: "good", detail: notes[0] || "follows Contoso Code standards" };
  if (score >= 0) return { tone: "warning", detail: notes[0] || "review against Standards" };
  return { tone: "bad", detail: notes[0] || "fails Contoso Code standards" };
}

function refreshCodeStandards(formula?: string) {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  const badge = $("code-standards");
  if (!badge) return;
  const scored = scoreCodeStandards(formula ?? draft?.value ?? "");
  badge.classList.remove("is-good", "is-warning", "is-bad");
  badge.classList.add("is-" + scored.tone);
  const label = "Standards: " + scored.tone + " — " + scored.detail;
  badge.title = label;
  badge.setAttribute("aria-label", label);
}

function updateCodeResultStubs(calcId: string | null) {
  const stub = (calcId && CODE_RESULT_STUBS[calcId]) || { prev: "—", curr: "—" };
  const prev = $("code-result-prev");
  if (prev) prev.textContent = stub.prev;
  renderCurrentResult();
}

/** Current Result needs model data — refuse to fake it without Full data access. */
function renderCurrentResult() {
  const curr = $("code-result-curr");
  const hint = $("code-result-curr-hint");
  if (!curr) return;
  if (!runePermissions.fullDataAccess) {
    curr.textContent = FULL_DATA_REQUIRED_MSG;
    curr.classList.add("is-gated");
    if (hint) {
      hint.hidden = false;
      hint.textContent = "Needs Full data access to evaluate";
    }
    renderInspectResultMeta(true);
    return;
  }
  const stub = (openCodeCalcId && CODE_RESULT_STUBS[openCodeCalcId]) || null;
  // Demo: show a slightly higher current than previous when both are currency stubs.
  let shown = stub ? stub.curr : "—";
  if (stub && stub.prev === "$1,248,310" && !/·/.test(stub.curr)) {
    shown = "$1,250,245";
  }
  curr.textContent = shown;
  curr.classList.remove("is-gated");
  if (hint) {
    hint.hidden = true;
    hint.textContent = "";
  }
  renderInspectResultMeta(false);
}

/** Demo: refresh Current Result only — never runs on formula edit. */
function refreshCurrentResult() {
  const curr = $("code-result-curr");
  const btn = $("code-result-refresh");
  if (!curr) return;
  if (!runePermissions.fullDataAccess) {
    renderCurrentResult();
    if (btn) {
      btn.classList.remove("is-spinning");
      void (btn as HTMLElement).offsetWidth;
      btn.classList.add("is-spinning");
    }
    setStatus("Full data access required for Current Result");
    setPose("idle");
    return;
  }
  const base =
    (openCodeCalcId && CODE_RESULT_STUBS[openCodeCalcId]?.curr) ||
    curr.textContent ||
    "—";
  // Tiny stub jitter so a click is visibly different without implying live eval.
  const stamp = new Date().toLocaleTimeString("en-US", {
    hour12: false,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
  const next = base === "—" ? "—" : base.replace(/\s*·\s*\d{2}:\d{2}:\d{2}$/, "") + " · " + stamp;
  if (openCodeCalcId && CODE_RESULT_STUBS[openCodeCalcId]) {
    CODE_RESULT_STUBS[openCodeCalcId].curr = next;
  }
  renderCurrentResult();
  if (btn) {
    btn.classList.remove("is-spinning");
    void (btn as HTMLElement).offsetWidth;
    btn.classList.add("is-spinning");
  }
  setStatus("Current result refreshed");
}

function insertAtCursor(textarea: HTMLTextAreaElement, text: string) {
  const start = textarea.selectionStart ?? textarea.value.length;
  const end = textarea.selectionEnd ?? start;
  const before = textarea.value.slice(0, start);
  const after = textarea.value.slice(end);
  textarea.value = before + text + after;
  const next = start + text.length;
  textarea.focus();
  textarea.setSelectionRange(next, next);
}

function markOpenCalcRow(id: string | null) {
  document.querySelectorAll<HTMLElement>(".code-calc-item[data-calc]").forEach((row) => {
    row.classList.toggle("is-open", !!id && row.getAttribute("data-calc") === id);
  });
}

function openCodeCalc(id: string) {
  const calc = activeCodeCalcs().find((c) => c.id === id);
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!calc || !draft) return;
  draftingNewCalc = false;
  pendingNewCalcMeta = {};
  newCalcAwait = "ready";
  openCodeCalcId = id;
  codeHistObjectKey = historyObjectKeyForOpenCalc();
  setCodeDraftValue(calc.formula, true);
  captureCompareBaseline(calc.formula);
  updateCodeCalcTitle(calcDisplayName(calc));
  updateCodeCalcKind(calc.kind);
  renderCalcContext(calc);
  renderInspectDocs(calc);
  renderCodeInspectHistory();
  draft.focus();
  draft.setSelectionRange(draft.value.length, draft.value.length);
  markOpenCalcRow(id);
  updateCodeResultStubs(id);
  setStatus("Opened " + calc.name);
}

function refCodeCalc(id: string) {
  const calc = activeCodeCalcs().find((c) => c.id === id);
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!calc || !draft) return;
  insertAtCursor(draft, calc.ref);
  pushCodeHistory(draft.value);
  refreshCodeStandards(draft.value);
  setStatus("Inserted " + calc.ref);
}

function parseFormulaName(formula: string): string | null {
  const first = (formula.split(/\r?\n/)[0] || "").trim();
  const m = first.match(/^([A-Za-z_][\w %]*)\s*=/);
  return m ? m[1].trim() : null;
}

function startNewCalc() {
  draftingNewCalc = true;
  pendingNewCalcMeta = {};
  newCalcAwait = "kind";
  openCodeCalcId = null;
  codeHistObjectKey = historyObjectKeyForOpenCalc();
  markOpenCalcRow(null);
  updateCodeCalcTitle("New calculation");
  updateCodeCalcKind(null);
  renderCalcContext(null);
  renderInspectDocs(null);
  renderCodeInspectHistory();
  setCodeDraftValue("New Measure =\n", true);
  updateCodeResultStubs(null);
  appendBubble(
    "assistant",
    "New calc — tell me the kind (measure or calculated column), the name, and for a column which table it lives on (Fact Sales, Dim Date, or Dim Product). Once that’s set, hit Apply and I’ll bind the formula.",
  );
  setStatus("New calc — awaiting kind");
}

function applyCodeCalc(): boolean {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!draft) return false;
  if (!assertDemoWrite("Apply")) return false;
  const formula = draft.value;

  if (draftingNewCalc || !openCodeCalcId) {
    const name = pendingNewCalcMeta.name || parseFormulaName(formula);
    if (!name || /^new measure$/i.test(name)) {
      appendBubble(
        "assistant",
        "I still need a real name (and kind / table if it’s a column) before Apply can create this. Reply in chat, then Apply again.",
      );
      setStatus("New calc needs name from Rune chat");
      return false;
    }
    const tableMatch = formula.match(/'([^']+)'\[/);
    const kind: CodeCalcKind =
      pendingNewCalcMeta.kind ||
      (tableMatch && /\[Amount\]|\[Cost\]|\[Date\]|\[BrandName\]/.test(formula) ? "column" : "measure");
    const table =
      kind === "column" ? pendingNewCalcMeta.table || tableMatch?.[1] : pendingNewCalcMeta.table;
    if (kind === "column" && !table) {
      appendBubble(
        "assistant",
        "Calculated columns need a home table — reply with Fact Sales, Dim Date, or Dim Product, then Apply again.",
      );
      setStatus("New calc needs home table");
      return false;
    }
    // Keep the formula first line on the bound name.
    const body = formula.includes("=") ? formula.split("=").slice(1).join("=").replace(/^\s*\n?/, "") : formula;
    const boundFormula = name + " =\n" + body;
    codeNewCalcSerial += 1;
    const id = "new-calc-" + codeNewCalcSerial;
    const calc: CodeCalc = {
      id,
      kind,
      name,
      table: kind === "column" ? table : undefined,
      formula: boundFormula,
      ref: kind === "measure" ? "[" + name + "]" : "'" + (table || "Fact Sales") + "'[" + name + "]",
    };
    activeCodeCalcs().push(calc);
    CODE_RESULT_STUBS[id] = { prev: "—", curr: "—" };
    draftingNewCalc = false;
    pendingNewCalcMeta = {};
    newCalcAwait = "ready";
    renderCodeCalcs();
    openCodeCalc(id);
    const projectName = openProjects.find((p) => p.id === selectedProjectId)?.name || "session";
    const applySource = lastFormulaTouchSource === "ai" ? "ai" : "manual";
    recordHistoryChange({
      objectKey: (calc.kind === "column" ? "column:" : "measure:") + calc.id,
      title: calc.name,
      description: "Created calculation",
      kind: calc.kind === "column" ? "column" : "measure",
      source: applySource,
      status: "created",
      diff: boundFormula
        .split("\n")
        .map((line) => "+ " + line)
        .join("\n"),
      properties: [
        { name: "Kind", before: "—", after: calc.kind },
        { name: "Table", before: "—", after: calc.table || "—" },
      ],
      validation: { tests: "No tests bound", standards: "New calc · review pending" },
    });
    lastFormulaTouchSource = "manual";
    appendBubble("assistant", "Applied — created " + calcDisplayName(calc) + " in " + projectName + ".");
    setStatus("Applied new calc");
    return true;
  }

  const calc = activeCodeCalcs().find((c) => c.id === openCodeCalcId);
  if (!calc) return false;
  const beforeFormula = calc.formula;
  calc.formula = formula;
  const named = parseFormulaName(formula);
  if (named) calc.name = named;
  calc.ref = calc.kind === "measure" ? "[" + calc.name + "]" : "'" + (calc.table || "Table") + "'[" + calc.name + "]";
  captureCompareBaseline(formula);
  updateCodeCalcTitle(calcDisplayName(calc));
  updateCodeCalcKind(calc.kind);
  renderCalcContext(calc);
  renderCodeCalcs();
  markOpenCalcRow(calc.id);
  const stub = CODE_RESULT_STUBS[calc.id] || { prev: "—", curr: "—" };
  CODE_RESULT_STUBS[calc.id] = { prev: stub.curr, curr: stub.curr };
  updateCodeResultStubs(calc.id);
  const applySource = lastFormulaTouchSource === "ai" ? "ai" : "manual";
  recordHistoryChange({
    objectKey: (calc.kind === "column" ? "column:" : "measure:") + calc.id,
    title: calc.name,
    description: "Updated calculation logic",
    kind: calc.kind === "column" ? "column" : "measure",
    source: applySource,
    status: "modified",
    diff: buildExpressionDiff(beforeFormula, formula),
    properties: [{ name: "Expression", before: beforeFormula.slice(0, 120), after: formula.slice(0, 120) }],
    validation: { tests: "Not run offline", standards: "—" },
  });
  lastFormulaTouchSource = "manual";
  appendBubble("assistant", "Applied — updated " + calcDisplayName(calc) + ".");
  setStatus("Applied " + calc.name);
  return true;
}

function filterCodeCalcs(query: string) {
  const q = query.trim().toLowerCase();
  let visible = 0;
  document.querySelectorAll<HTMLLIElement>("#code-calc-list > li").forEach((li) => {
    const hay = (li.getAttribute("data-search") || "").toLowerCase();
    const show = !q || hay.includes(q);
    li.hidden = !show;
    if (show) visible += 1;
  });
  const empty = $("code-calc-empty");
  if (empty) empty.hidden = visible > 0;
}

function renderCodeCalcs() {
  const list = $("code-calc-list");
  if (!list) return;
  list.innerHTML = activeCodeCalcs().map((calc) => {
    const kindLabel =
      calc.kind === "measure"
        ? "Measure"
        : "Column · " + (calc.table || "table");
    const search = [calc.name, calc.kind, calc.table || "", calc.ref].join(" ");
    const openCls = calc.id === openCodeCalcId ? " is-open" : "";
    return (
      '<li class="code-calc-item' + openCls + '" data-calc="' + calc.id +
      '" data-search="' + search.replace(/"/g, "&quot;") + '">' +
      '<div class="code-calc-meta">' +
      '<span class="code-calc-name">' + calc.name + "</span>" +
      '<span class="code-calc-kind">' + kindLabel + "</span>" +
      "</div>" +
      '<div class="code-calc-actions">' +
      '<button type="button" data-calc-open="' + calc.id + '">Open</button>' +
      '<button type="button" data-calc-ref="' + calc.id + '">Ref</button>' +
      "</div>" +
      "</li>"
    );
  }).join("");
}

type CodeDockTab = "calcs" | "compare";

function selectCodeDockTab(tab: CodeDockTab) {
  document.querySelectorAll<HTMLButtonElement>("[data-code-tab]").forEach((btn) => {
    const id = btn.getAttribute("data-code-tab") || "";
    btn.setAttribute("aria-selected", id === tab ? "true" : "false");
  });
  const calcs = $("code-panel-calcs");
  const compare = $("code-panel-compare");
  if (calcs) calcs.hidden = tab !== "calcs";
  if (compare) compare.hidden = tab !== "compare";
}

function wireCodeStage() {
  renderCodeCalcs();

  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (draft) {
    pushCodeHistory(draft.value);
    captureCompareBaseline(draft.value);
    refreshCodeStandards(draft.value);
    updateCodeResultStubs(openCodeCalcId);
    const initial = activeCodeCalcs().find((c) => c.id === openCodeCalcId);
    updateCodeCalcTitle(initial ? calcDisplayName(initial) : "New calculation");
    updateCodeCalcKind(initial ? initial.kind : null);
    renderCalcContext(initial || null);
    renderInspectDocs(initial || null);
    draft.addEventListener("input", () => {
      if (codeHistoryQuiet) return;
      refreshCodeStandards(draft.value);
      if (codeHistoryTimer != null) window.clearTimeout(codeHistoryTimer);
      codeHistoryTimer = window.setTimeout(() => {
        pushCodeHistory(draft.value);
        codeHistoryTimer = null;
      }, 280);
    });
  }

  document.querySelectorAll<HTMLButtonElement>("[data-formula-tool]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = btn.getAttribute("data-formula-tool") || "";
      if (isFormulaToolId(id)) runFormulaTool(id);
    });
  });

  $("code-copy")?.addEventListener("click", () => copyCodeDraft());
  $("code-undo")?.addEventListener("click", () => undoCodeDraft());
  $("code-redo")?.addEventListener("click", () => redoCodeDraft());
  $("code-new-calc")?.addEventListener("click", () => startNewCalc());
  $("code-apply")?.addEventListener("click", () => applyCodeCalc());
  $("code-result-refresh")?.addEventListener("click", () => refreshCurrentResult());
  $("code-result-copy")?.addEventListener("click", () => copyCurrentResult());


  document.querySelectorAll<HTMLButtonElement>("[data-inspector-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.getAttribute("data-inspector-tab") as InspectorTab | null;
      if (tab) selectInspectorTab(tab);
    });
  });

  wireHistoryStage();
  $("inspect-open-history-stage")?.addEventListener("click", () => {
    openHistoryStageForChange(changesForObject(codeHistObjectKey)[0]?.id || null);
  });

  const search = $("code-calc-search") as HTMLInputElement | null;
  search?.addEventListener("input", () => filterCodeCalcs(search.value));

  $("code-calc-list")?.addEventListener("click", (e) => {
    const target = e.target as HTMLElement | null;
    if (!target) return;
    const openId = target.getAttribute("data-calc-open");
    const refId = target.getAttribute("data-calc-ref");
    if (openId) openCodeCalc(openId);
    else if (refId) refCodeCalc(refId);
  });

  document.querySelectorAll<HTMLButtonElement>("[data-code-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.getAttribute("data-code-tab");
      if (tab === "calcs" || tab === "compare") selectCodeDockTab(tab);
    });
  });
  selectCodeDockTab("calcs");

  const sideDock = $("code-side-dock");
  const collapseBtn = $("code-dock-collapse");
  const restoreBtn = $("code-dock-restore") as HTMLButtonElement | null;
  const setCodeDockCollapsed = (collapsed: boolean) => {
    if (!sideDock) return;
    sideDock.classList.toggle("is-collapsed", collapsed);
    collapseBtn?.setAttribute("aria-expanded", collapsed ? "false" : "true");
    if (restoreBtn) restoreBtn.hidden = !collapsed;
  };
  collapseBtn?.addEventListener("click", () => setCodeDockCollapsed(true));
  restoreBtn?.addEventListener("click", () => setCodeDockCollapsed(false));
}

function isStandardsSection(value: string): value is StandardsSectionId {
  return (STANDARDS_SECTIONS as string[]).includes(value);
}

function applyDockWidth(pct: number) {
  const clamped = Math.min(DOCK_MAX_PCT, Math.max(DOCK_MIN_PCT, pct));
  dockWidthPct = clamped;
  const chat = $("rune-chat");
  if (chat) {
    chat.style.setProperty("--rune-dock-width", clamped + "%");
    if (takeover) {
      // Expand is full-bleed; don't pin the dock's inline width over fixed layout.
      chat.style.flexBasis = "";
      chat.style.width = "";
      chat.style.maxWidth = "";
    } else {
      chat.style.flexBasis = clamped + "%";
      chat.style.width = clamped + "%";
      chat.style.maxWidth = "";
    }
  }
  const handle = $("dock-resize");
  if (handle) handle.setAttribute("aria-valuenow", String(Math.round(clamped)));
}

function wireDockResize() {
  const handle = $("dock-resize");
  const body = document.querySelector(".workbench-body") as HTMLElement | null;
  if (!handle || !body) return;

  applyDockWidth(dockWidthPct);

  const setFromClientX = (clientX: number) => {
    const rect = body.getBoundingClientRect();
    if (rect.width <= 0) return;
    applyDockWidth(((clientX - rect.left) / rect.width) * 100);
  };

  handle.addEventListener("pointerdown", (e) => {
    if (takeover) return;
    e.preventDefault();
    handle.setPointerCapture(e.pointerId);
    document.body.classList.add("dock-resizing");
    setFromClientX(e.clientX);
  });
  handle.addEventListener("pointermove", (e) => {
    if (!document.body.classList.contains("dock-resizing")) return;
    setFromClientX(e.clientX);
  });
  const endResize = (e: PointerEvent) => {
    if (!document.body.classList.contains("dock-resizing")) return;
    document.body.classList.remove("dock-resizing");
    try {
      handle.releasePointerCapture(e.pointerId);
    } catch {
      /* already released */
    }
  };
  handle.addEventListener("pointerup", endResize);
  handle.addEventListener("pointercancel", endResize);

  handle.addEventListener("keydown", (e) => {
    if (takeover) return;
    if (e.key === "ArrowLeft") {
      e.preventDefault();
      applyDockWidth(dockWidthPct - 2);
    } else if (e.key === "ArrowRight") {
      e.preventDefault();
      applyDockWidth(dockWidthPct + 2);
    } else if (e.key === "Home") {
      e.preventDefault();
      applyDockWidth(DOCK_MIN_PCT);
    } else if (e.key === "End") {
      e.preventDefault();
      applyDockWidth(DOCK_MAX_PCT);
    }
  });
}

function selectStandardsSection(id: StandardsSectionId) {
  const editor = $("standards-editor") as HTMLTextAreaElement | null;
  if (editor) standardsDrafts[standardsSection] = editor.value;
  standardsSection = id;
  document.querySelectorAll<HTMLButtonElement>(".standards-section-nav [data-std-section]").forEach((btn) => {
    const section = btn.getAttribute("data-std-section");
    if (section === id) btn.setAttribute("aria-current", "true");
    else btn.removeAttribute("aria-current");
  });
  const label = $("standards-section-label");
  if (label) label.textContent = STANDARDS_SECTION_LABELS[id];
  if (editor) editor.value = standardsDrafts[id];
}

function wireStandardsEditor() {
  const editor = $("standards-editor") as HTMLTextAreaElement | null;
  if (editor) editor.value = standardsDrafts[standardsSection];
  const label = $("standards-section-label");
  if (label) label.textContent = STANDARDS_SECTION_LABELS[standardsSection];

  document.querySelectorAll<HTMLButtonElement>(".standards-section-nav [data-std-section]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const section = btn.getAttribute("data-std-section") || "";
      if (isStandardsSection(section)) selectStandardsSection(section);
    });
  });
  editor?.addEventListener("input", () => {
    standardsDrafts[standardsSection] = editor.value;
  });
  editor?.addEventListener("change", () => {
    const section = standardsSection;
    const text = editor.value;
    standardsDrafts[section] = text;
    if (!assertDemoWrite("save standards history", { chat: false })) return;
    recordHistoryChange({
      objectKey: "standards:" + section,
      title: STANDARDS_SECTION_LABELS[section] || section,
      description: "Updated standards text",
      kind: "standards",
      source: "manual",
      status: "modified",
      diff: text
        .split("\n")
        .slice(0, 12)
        .map((line) => "  " + line)
        .join("\n"),
      properties: [{ name: "Section", before: section, after: section }],
      validation: { tests: "—", standards: "Draft saved locally" },
    });
  });
}

function wireChrome() {
  navButtons().forEach((btn) => {
    btn.addEventListener("click", () => {
      const stage = btn.getAttribute("data-stage") || "";
      if (isStage(stage)) switchStage(stage);
    });
  });

  $("rune-expand")?.addEventListener("click", () => {
    if (takeover) exitTakeover();
    else enterTakeover();
  });
  $("rune-minimize")?.addEventListener("click", () => minimizeDock());
  $("rune-edge")?.addEventListener("click", () => restoreDock());
  $("new-chat")?.addEventListener("click", newChat);
  $("rune-permissions")?.addEventListener("click", (e) => {
    e.stopPropagation();
    toggleDockMenu("permissions-menu", "rune-permissions");
  });
  $("rune-skills")?.addEventListener("click", (e) => {
    e.stopPropagation();
    toggleDockMenu("skills-menu", "rune-skills");
  });
  $("perm-read-only")?.addEventListener("change", (e) => {
    setRunePermissions({ readOnly: !!(e.target as HTMLInputElement).checked });
    setStatus(
      runePermissions.readOnly
        ? "Read only on — Apply and demo writes blocked"
        : "Read only off — Apply and demo writes allowed",
    );
  });
  $("perm-auto-approve")?.addEventListener("change", (e) => {
    setRunePermissions({ autoApprove: !!(e.target as HTMLInputElement).checked });
    setStatus(
      runePermissions.autoApprove
        ? "Auto approve on — Read only turned off"
        : "Auto approve off",
    );
  });
  $("perm-full-data")?.addEventListener("change", (e) => {
    setRunePermissions({ fullDataAccess: !!(e.target as HTMLInputElement).checked });
    setStatus(
      runePermissions.fullDataAccess
        ? "Full data access on — DAX query / Trace avenues allowed (demo)"
        : "Full data access off — data avenues blocked",
    );
  });
  $("permissions-menu")?.addEventListener("click", (e) => e.stopPropagation());
  $("skills-menu")?.addEventListener("click", (e) => e.stopPropagation());
  document.addEventListener("click", () => closeDockMenus());
  syncPermissionControls();
  syncExpandControl();

  $("open-settings")?.addEventListener("click", openSettings);
  $("settings-close")?.addEventListener("click", closeSettings);
  $("settings-done")?.addEventListener("click", () => {
    syncEfficiencySettingsFromUi();
    closeSettings();
  });
  $("settings-backdrop")?.addEventListener("click", (e) => {
    if (e.target === $("settings-backdrop")) closeSettings();
  });
  document.querySelectorAll<HTMLInputElement>('input[name="rune-theme"]').forEach((el) => {
    el.addEventListener("change", () => {
      if (el.checked && (el.value === "dark" || el.value === "light")) applyTheme(el.value);
    });
  });
  applyTheme(loadStoredTheme());
  $("setting-show-usage")?.addEventListener("change", syncEfficiencySettingsFromUi);
  $("setting-show-session-cost")?.addEventListener("change", syncEfficiencySettingsFromUi);
  $("efficiency-refresh")?.addEventListener("click", () => refreshEfficiencyDashboard());
  $("session-cost-link")?.addEventListener("click", () => {
    switchStage("health");
    selectHealthTab("efficiency");
  });
  document.querySelectorAll<HTMLButtonElement>("[data-health-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.getAttribute("data-health-tab");
      if (tab === "model" || tab === "efficiency") selectHealthTab(tab);
    });
  });
  setModelHealthAskRuneHandler((prompt) => {
    // User click authorizes the assist — never auto-prompt on Health entry.
    if (takeover) exitTakeover();
    sendChatMessage(prompt);
  });
  wireModelHealthExports(apiCall);
  document.addEventListener("rune:tool-invocation", ((e: CustomEvent) => {
    if (e.detail && typeof e.detail === "object") ingestToolInvocation(e.detail as Record<string, unknown>);
  }) as EventListener);
  document.addEventListener("rune:stage", ((e: CustomEvent) => {
    if (!e.detail || e.detail.stage !== "health") return;
    const tab = e.detail.tab === "efficiency" ? "efficiency" : "model";
    selectHealthTab(tab);
  }) as EventListener);
  // Default Health landing is Model Health (maintenance instrument panel).
  selectHealthTab("model");
  apiCall<any>("efficiency_settings").then((prefs) => {
    if (!prefs) return;
    efficiencyPrefs.showUsageDetails = prefs.show_usage_details !== false;
    efficiencyPrefs.showSessionCost = prefs.show_session_cost !== false;
    const showUsage = $("setting-show-usage") as HTMLInputElement | null;
    const showCost = $("setting-show-session-cost") as HTMLInputElement | null;
    if (showUsage) showUsage.checked = efficiencyPrefs.showUsageDetails;
    if (showCost) showCost.checked = efficiencyPrefs.showSessionCost;
    updateSessionCostLabel({ empty: true, empty_label: "Session: —" });
  });

  $("propose-accept")?.addEventListener("click", () => {
    if (pendingPropose) {
      const next = pendingPropose;
      pendingPropose = null;
      hidePropose();
      switchStage(next);
      setPose("celebrating");
      window.setTimeout(() => setPose("idle"), 900);
    }
  });
  $("propose-dismiss")?.addEventListener("click", () => {
    pendingPropose = null;
    hidePropose();
    setPose("idle");
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeDockMenus();
      if (takeover) {
        exitTakeover();
        return;
      }
      if (dockMinimized) {
        restoreDock();
        return;
      }
      closeSettings();
      hidePropose();
    }
  });

  wireDockResize();
  wireStandardsEditor();
}

function runAutoDemo() {
  window.setTimeout(() => {
    enterTakeover();
    window.setTimeout(() => {
      exitTakeover();
      proposeStage("code", "Edit a DAX measure");
      window.setTimeout(() => {
        if (pendingPropose === "code") {
          pendingPropose = null;
          hidePropose();
          switchStage("code");
          setPose("celebrating");
        }
        window.setTimeout(() => {
          setPose("idle");
          const api = (window as any).pywebview && (window as any).pywebview.api;
          if (api && typeof api.finish === "function") {
            setStatus("Finished. The window closes by itself.");
            api.finish({ ui: "workbench", stage: current, takeover: false });
          }
        }, 600);
      }, 700);
    }, 600);
  }, 400);
}

const workbench = {
  stages: STAGES.slice(),
  getStage: () => current,
  isTakeover: () => takeover,
  isSessionActive: () => sessionActive,
  isSplashVisible: () => splashVisible,
  getSelectedProject: () => openProjects.find((p) => p.id === selectedProjectId) || null,
  getOpenProjects: () => openProjects.slice(),
  syncConnectedFile,
  connectSessionFile,
  selectHistoryChange: (id: string) => {
    selectHistoryChange(id);
    return !!findChange(id);
  },
  openHistoryStageForChange: (id: string | null) => openHistoryStageForChange(id),
  getHistoryChanges: () => getLedgerChanges().slice(),
  isShowingHistorySeed: () => isShowingHistorySeed(),
  getHistoryFileKey: () => getActiveHistoryFileKey(),
  loadHistoryForFile: (fileKey: string) => loadHistoryForConnectedFile(fileKey),
  persistHistory: () => persistHistoryLedger(),
  recordHistoryChange: (input: HistoryRecordInput) => recordHistoryChange(input),
  recordHistoryBatch: (
    inputs: HistoryRecordInput[],
    meta: { title: string; description?: string; source?: HistoryRecordInput["source"] },
  ) => recordHistoryBatch(inputs, meta),
  recordExternalHistoryChange: (input: HistoryRecordInput) =>
    recordHistoryChange({ ...input, source: "external" }),
  undoViaBridge: (changeId: string, forceDrift?: boolean) => undoViaBridge(changeId, !!forceDrift),
  applyTheme,
  switchStage: (id: string) => (isStage(id) ? switchStage(id) : false),
  proposeStage: (id: string, reason?: string) => (isStage(id) ? proposeStage(id, reason) : false),
  enterTakeover,
  exitTakeover,
  minimizeDock,
  restoreDock,
  isDockMinimized: () => dockMinimized,
  getRunePermissions,
  setRunePermissions,
  newChat,
  launchSession: (projectId?: string) => launchSession(projectId),
  markLoadReady,
  /** Formula box — Rune/shell may inject, highlight, and apply. */
  getCodeDraft,
  setCodeDraft,
  selectCodeRange,
  highlightCodeText,
  applyCodeCalc,
  /** Formula toolbelt + Efficiency Phase 1 hooks. */
  runFormulaTool: (id: string) => (isFormulaToolId(id) ? (runFormulaTool(id), true) : false),
  getToolInvocationLog,
  recordToolInvocation,
  /** Model field→field relationship draft hooks (demo / future DnD). */
  proposeModelRelationship: (from: ModelFieldRef, to: ModelFieldRef) => {
    if (!isModelTable(from.table) || !isModelTable(to.table) || !from.field || !to.field) return false;
    proposeFieldRelationship(from, to);
    return true;
  },
  applyModelRelationshipDraft: () => {
    if (!modelRelDraft) return false;
    applyRelationshipDraft();
    return true;
  },
  cancelModelRelationshipDraft: () => {
    cancelRelationshipDraft();
    return true;
  },
  fitModelCamera,
  setPose: (pose: string) => {
    if (pose === "idle" || pose === "casting" || pose === "celebrating" || pose === "busy") {
      setPose(pose);
      return true;
    }
    return false;
  },
  openSettings,
  closeSettings,
  configure: (settings: {
    auto?: boolean;
    page?: string;
    demo?: boolean;
    skipLaunch?: boolean;
    splashThresholdMs?: number;
    readyDelayMs?: number;
    openProjects?: OpenProject[];
  }) => {
    if (typeof settings.splashThresholdMs === "number" && settings.splashThresholdMs >= 0) {
      splashThresholdMs = settings.splashThresholdMs;
    }

    if (typeof settings.demo === "boolean") {
      demoMode = settings.demo;
    } else if (settings.demo !== false) {
      demoMode = true;
    }

    if (Array.isArray(settings.openProjects) && settings.openProjects.length) {
      openProjects = normalizeProjects(settings.openProjects);
      discoverySource = "config";
    } else if (settings.demo !== false) {
      openProjects = DEMO_OPEN_PROJECTS.slice();
      discoverySource = "demo";
    }
    syncConnectedFile({ refreshCode: false });

    const finishReady = () => {
      if (settings.auto || settings.skipLaunch) {
        loadReady = true;
        clearSplashTimer();
        hideSplash();
        hideWelcome();
        const first = openProjects[0] || DEMO_OPEN_PROJECTS[0];
        selectedProjectId = first.id;
        launchSession(first.id);
        setStatus("Ready.");
        setPose("idle");
        if (settings.auto) runAutoDemo();
        return;
      }
      markLoadReady();
      setPose("idle");
    };

    configureOwnsReady = true;
    const delay = typeof settings.readyDelayMs === "number" ? Math.max(0, settings.readyDelayMs) : 0;
    // force-splash / screenshot path: hold readiness and (re)arm the hover splash
    if (delay > 0 && !settings.auto && !settings.skipLaunch) {
      loadReady = false;
      sessionActive = false;
      hideWelcome();
      const chrome = $("workbench-chrome");
      if (chrome) chrome.hidden = true;
      document.body.classList.add("launch-boot");
      document.body.classList.remove("session-active");
      armSplashTimer();
      window.setTimeout(finishReady, delay);
      return;
    }
    armSplashTimer();
    finishReady();
  },
};

(window as any).workbench = workbench;
(window as any).runeWorkbench = workbench;

function installCanvasPersistBridge() {
  setCanvasPersistBridge({
    load: async (fileKey) => {
      const api = (window as any).pywebview && (window as any).pywebview.api;
      const capability = {
        available: false,
        reason: "No image-generation provider is configured on this endpoint yet.",
        provider: null as string | null,
        model: null as string | null,
      };
      if (api && typeof api.image_generation_capabilities === "function") {
        try {
          const caps = await Promise.resolve(api.image_generation_capabilities());
          if (caps && typeof caps === "object") {
            capability.available = !!caps.available;
            capability.reason = String(caps.reason || capability.reason);
            capability.provider = caps.provider ?? null;
            capability.model = caps.model ?? null;
          }
        } catch {
          /* keep defaults */
        }
      }
      if (api && typeof api.canvas_load === "function") {
        const result = await Promise.resolve(api.canvas_load(fileKey));
        if (result && result.ok) {
          if (result.image_generation && typeof result.image_generation === "object") {
            capability.available = !!result.image_generation.available;
            capability.reason = String(result.image_generation.reason || capability.reason);
          }
          return {
            spec: result.spec ? validateDesignSpec(result.spec) : null,
            versions: Array.isArray(result.versions) ? (result.versions as DesignVersion[]) : [],
            capability,
          };
        }
        return { spec: null, versions: [], capability };
      }
      return null;
    },
    save: async (fileKey, spec: DesignSpec, versions: DesignVersion[]) => {
      const api = (window as any).pywebview && (window as any).pywebview.api;
      if (api && typeof api.canvas_save === "function") {
        const result = await Promise.resolve(api.canvas_save(fileKey, { spec, versions }));
        return !!(result && result.ok);
      }
      return false;
    },
  });
}

wireLaunch();
wireChrome();
wireLocalChat();
wireModelStage();
wireCodeStage();
installCanvasPersistBridge();
wireCanvasStage();

STAGES.forEach((id) => {
  const el = stageEl(id);
  if (!el) return;
  if (id === current) {
    el.hidden = false;
    el.classList.add("is-active");
  } else {
    el.hidden = true;
    el.classList.remove("is-active");
  }
});

window.addEventListener("pywebviewready", () => {
  const api = (window as any).pywebview.api;
  setStatus("Connected. Waiting for Python…");
  if (api && typeof api.ready === "function") {
    api.ready({
      edge: (navigator.userAgent.match(/Edg\/([\d.]+)/) || [])[1] || null,
      ui: "workbench",
    });
  }
});

// Offline scaffold (file:// without the shell): greet once the page has settled,
// unless configure() already owns readiness (shell / --force-splash / harness).
if (!(window as any).pywebview) {
  setStatus("Scaffold · open via shell for the live bridge");
  window.setTimeout(() => {
    if (!loadReady && !configureOwnsReady) markLoadReady();
  }, 50);
}
