/** Shared workbench chrome/session state + helpers used by stage modules.
 *
 * Late hooks break circular imports (chat ↔ code ↔ model) without a framework.
 */

import { $ } from "./dom";
import {
  DEMO_OPEN_PROJECTS,
  DOCK_DEFAULT_PCT,
  DOCK_MAX_PCT,
  DOCK_MIN_PCT,
  DEFAULT_SPLASH_MS,
  DEFAULT_STANDARDS_TEXT,
  isStage,
  labelOf,
  type OpenProject,
  type PoseId,
  type StageId,
  type StandardsSectionId,
} from "./workbench-types";
import {
  applyPermissionPatch,
  demoWriteBlockedMessage,
  demoWritesAllowed,
  type RunePermissions,
} from "./rune-permissions";

export type WorkbenchHooks = {
  appendBubble: (
    role: "user" | "assistant",
    text: string,
    opts?: { actions?: boolean },
  ) => HTMLElement | void;
  sendChatMessage: (raw: string) => void;
  renderCurrentResult: () => void;
  refreshModelAfterLayout: () => void;
  syncHealthChatSuggestions: (active: boolean) => void;
  tryDemoFormulaChat: (text: string) => boolean;
  tryBindNewCalcChat: (text: string) => boolean;
};

const hooks: WorkbenchHooks = {
  appendBubble: () => undefined,
  sendChatMessage: () => undefined,
  renderCurrentResult: () => undefined,
  refreshModelAfterLayout: () => undefined,
  syncHealthChatSuggestions: () => undefined,
  tryDemoFormulaChat: () => false,
  tryBindNewCalcChat: () => false,
};

export function registerWorkbenchHooks(partial: Partial<WorkbenchHooks>) {
  Object.assign(hooks, partial);
}

export function appendBubble(
  role: "user" | "assistant",
  text: string,
  opts?: { actions?: boolean },
) {
  return hooks.appendBubble(role, text, opts);
}

export function sendChatMessage(raw: string) {
  hooks.sendChatMessage(raw);
}

export function tryDemoFormulaChat(text: string): boolean {
  return hooks.tryDemoFormulaChat(text);
}

export function tryBindNewCalcChat(text: string): boolean {
  return hooks.tryBindNewCalcChat(text);
}

export let current: StageId = "standards";
export let lastStageBeforeTakeover: StageId = "standards";
export let takeover = false;
export let switching = false;
export let pendingPropose: StageId | null = null;
export let reduceMotion = false;

export let sessionActive = false;
export let loadReady = false;
/** When true, shell/configure owns readiness — offline auto-ready must not steal it. */
export let configureOwnsReady = false;
export let splashVisible = false;
export let splashTimer: number | null = null;
export let splashThresholdMs = DEFAULT_SPLASH_MS;
export let selectedProjectId: string | null = null;
export let openProjects: OpenProject[] = DEMO_OPEN_PROJECTS.slice();
export let discoverySource: "demo" | "bridge" | "config" | "live" | "fake" | "error" = "demo";
/** Shell mode: demo (Contoso) | fake (offline MCP Contoso) | live (Desktop). */
export let pbiMode: "demo" | "fake" | "live" = "demo";
export let discoveryError: string | null = null;
export let discoveryMessage: string | null = null;
/** Shell --demo / no live chatBridge — local replies complete the UI. */
export let demoMode = true;
export let dockWidthPct = DOCK_DEFAULT_PCT;
/** Dock collapsed to a floating Rune on the left edge. */
export let dockMinimized = false;
/** Expand takeover has begun a chat (hides empty hero thread state). */
export let takeoverChatting = false;

/** Demo permission toggles — Full data access off by default blocks DAX query / Trace avenues. */
export const runePermissions: RunePermissions = {
  readOnly: true,
  autoApprove: false,
  fullDataAccess: false,
};
export const FULL_DATA_REQUIRED_MSG = "Full data access required";
export let standardsSection: StandardsSectionId = "general";
export const standardsDrafts: Record<StandardsSectionId, string> = {
  general: DEFAULT_STANDARDS_TEXT.general,
  model: DEFAULT_STANDARDS_TEXT.model,
  code: DEFAULT_STANDARDS_TEXT.code,
  history: DEFAULT_STANDARDS_TEXT.history,
  canvas: DEFAULT_STANDARDS_TEXT.canvas,
  health: DEFAULT_STANDARDS_TEXT.health,
};

try {
  reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
} catch {
  reduceMotion = false;
}

export function setPose(pose: PoseId) {
  const node = $("rune-expression");
  if (!node) return;
  node.setAttribute("data-pose", pose);
  node.setAttribute("title", pose.charAt(0).toUpperCase() + pose.slice(1));
}

export function setStatus(text: string) {
  const status = $("status");
  if (status) status.textContent = text;
}

export function navButtons(): NodeListOf<HTMLButtonElement> {
  return document.querySelectorAll<HTMLButtonElement>(".stage-nav [data-stage]");
}

export function stageEl(id: StageId): HTMLElement | null {
  return document.getElementById("stage-" + id);
}

/** Pass null while Expand/takeover owns the view — no stage should read as current. */
export function applyNav(id: StageId | null) {
  navButtons().forEach((btn) => {
    const stage = btn.getAttribute("data-stage");
    if (id && stage === id) btn.setAttribute("aria-current", "page");
    else btn.removeAttribute("aria-current");
  });
}

export function switchStage(id: StageId, opts?: { force?: boolean }): boolean {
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
  if (id !== "health") hooks.syncHealthChatSuggestions(false);
  switching = false;
  document.dispatchEvent(new CustomEvent("rune:stage", { detail: { stage: id } }));
  return true;
}
export function hidePropose() {
  const toast = $("propose-toast");
  if (toast) toast.classList.remove("is-visible");
}

export function proposeStage(id: StageId, reason?: string): boolean {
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

let _sessionOpenerBase = "Hi — I am Rune. Pick a starter or ask anything.";
export function bindSessionOpenerBase(text: string) {
  _sessionOpenerBase = text;
}
export function sessionOpenerFor(project: OpenProject | null): string {
  const base = _sessionOpenerBase;
  if (!project) return base;
  return base + " (" + project.name + " is open.)";
}

export function syncExpandControl() {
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

export function closeDockMenus() {
  for (const id of ["permissions-menu", "skills-menu"] as const) {
    const menu = $(id);
    if (menu) menu.hidden = true;
  }
  const permBtn = $("rune-permissions");
  const skillsBtn = $("rune-skills");
  if (permBtn) permBtn.setAttribute("aria-expanded", "false");
  if (skillsBtn) skillsBtn.setAttribute("aria-expanded", "false");
}

export function toggleDockMenu(menuId: "permissions-menu" | "skills-menu", buttonId: string) {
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

export function syncPermissionControls() {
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
  hooks.renderCurrentResult();
}

export function getRunePermissions() {
  return { ...runePermissions };
}

export function setRunePermissions(partial: Partial<RunePermissions>) {
  const next = applyPermissionPatch(runePermissions, partial);
  runePermissions.readOnly = next.readOnly;
  runePermissions.autoApprove = next.autoApprove;
  runePermissions.fullDataAccess = next.fullDataAccess;
  syncPermissionControls();
  return getRunePermissions();
}
/** Gate demo Apply / schema / history-recording paths when Read only is on. */
export function assertDemoWrite(action: string, opts?: { chat?: boolean }): boolean {
  if (demoWritesAllowed(runePermissions)) return true;
  const msg = demoWriteBlockedMessage(action);
  setStatus(msg);
  if (opts?.chat !== false) appendBubble("assistant", msg + ".");
  return false;
}
export function applyDockWidth(pct: number) {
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

export function minimizeDock() {
  if (dockMinimized) return;
  if (takeover) exitTakeover();
  closeDockMenus();
  dockMinimized = true;
  syncExpandControl();
  setStatus("Rune minimized — click him to restore");
  setPose("idle");
  document.dispatchEvent(new CustomEvent("rune:dock-minimized", { detail: { minimized: true } }));
}

export function restoreDock() {
  if (!dockMinimized) return;
  dockMinimized = false;
  syncExpandControl();
  applyDockWidth(dockWidthPct);
  setStatus("Chat with Rune");
  setPose("idle");
  ($("input") as HTMLInputElement | HTMLTextAreaElement | null)?.focus();
  document.dispatchEvent(new CustomEvent("rune:dock-minimized", { detail: { minimized: false } }));
}

export function threadHasMessages(): boolean {
  const log = $("log");
  return !!(log && log.querySelector(".bubble"));
}

export function enterTakeover() {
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

export function exitTakeover() {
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
  hooks.refreshModelAfterLayout();
  document.dispatchEvent(new CustomEvent("rune:takeover", { detail: { active: false, stage: resume } }));
}

export const efficiencyPrefs = {
  showUsageDetails: true,
  showSessionCost: true,
};

export function apiCall<T = any>(name: string, ...args: unknown[]): Promise<T | null> {
  const api = (window as any).pywebview && (window as any).pywebview.api;
  if (!api || typeof api[name] !== "function") return Promise.resolve(null);
  return Promise.resolve(api[name](...args)).catch(() => null);
}

export function wireDockResize() {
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

export function setTakeoverChatting(v: boolean) {
  takeoverChatting = v;
}
export function setLastStageBeforeTakeover(v: StageId) {
  lastStageBeforeTakeover = v;
}
export function setStandardsSection(v: StandardsSectionId) {
  standardsSection = v;
}
export function setSelectedProjectId(v: string | null) {
  selectedProjectId = v;
}
export function setOpenProjects(v: OpenProject[]) {
  openProjects = v;
}
export function setDiscoverySource(v: "demo" | "bridge" | "config" | "live" | "fake" | "error") {
  discoverySource = v;
}
export function setPbiMode(v: "demo" | "fake" | "live") {
  pbiMode = v;
}
export function setDiscoveryError(v: string | null) {
  discoveryError = v;
}
export function setDiscoveryMessage(v: string | null) {
  discoveryMessage = v;
}
export function setDemoMode(v: boolean) {
  demoMode = v;
}
export function setSessionActive(v: boolean) {
  sessionActive = v;
}
export function setLoadReady(v: boolean) {
  loadReady = v;
}
export function setConfigureOwnsReady(v: boolean) {
  configureOwnsReady = v;
}
export function setSplashVisible(v: boolean) {
  splashVisible = v;
}
export function setSplashTimer(v: number | null) {
  splashTimer = v;
}
export function setSplashThresholdMs(v: number) {
  splashThresholdMs = v;
}
export function setDockMinimized(v: boolean) {
  dockMinimized = v;
}

export function setPendingPropose(v: StageId | null) { pendingPropose = v; }
