// Workbench shell: launch entry → Rune band + stages + takeover (ADR-0006 IIFE).
// Launch: splash only if load ≥ threshold; then Rune greeting + open projects →
// Launch session opens full-size Rune takeover with persona opener (docs/rune-persona.md).
//
// Stage modules: model-stage, code-stage, dock-chat, standards-stage, health-efficiency.
// Canvas / Model Health / history-ledger remain dedicated modules.

import { SESSION_OPENER } from "./session-opener.generated";
import { wireBandChromeDensity, syncBandChromeDensity } from "./band-chrome";
import { $ } from "./dom";
import {
  DEMO_OPEN_PROJECTS,
  STAGES,
  isStage,
  labelOf,
  type OpenProject,
  type StageId,
} from "./workbench-types";
import {
  apiCall,
  applyNav,
  bindSessionOpenerBase,
  closeDockMenus,
  configureOwnsReady,
  current,
  demoMode,
  discoveryError,
  discoveryMessage,
  discoverySource,
  dockMinimized,
  pbiMode,
  efficiencyPrefs,
  enterTakeover,
  exitTakeover,
  getRunePermissions,
  hidePropose,
  loadReady,
  minimizeDock,
  navButtons,
  openProjects,
  pendingPropose,
  proposeStage,
  registerWorkbenchHooks,
  restoreDock,
  runePermissions,
  selectedProjectId,
  sessionActive,
  syncPermissionControls,
  setConfigureOwnsReady,
  setDemoMode,
  setDiscoveryError,
  setDiscoveryMessage,
  setDiscoverySource,
  setLoadReady,
  setOpenProjects,
  setPbiMode,
  setPendingPropose,
  setPose,
  setSelectedProjectId,
  setSessionActive,
  setSplashThresholdMs,
  setSplashTimer,
  setSplashVisible,
  setStatus,
  setRunePermissions,
  splashThresholdMs,
  splashTimer,
  splashVisible,
  stageEl,
  switchStage,
  syncExpandControl,
  takeover,
  toggleDockMenu,
  wireDockResize,
} from "./workbench-runtime";
import {
  loadCanvasForFile,
  setCanvasPersistBridge,
  wireCanvasStage,
} from "./canvas-stage";
import { validateDesignSpec, type DesignSpec, type DesignVersion } from "./design-spec";
import {
  setModelHealthAskRuneHandler,
  wireModelHealthExports,
} from "./model-health";
import {
  findChange,
  getActiveHistoryFileKey,
  getLedgerChanges,
  isShowingHistorySeed,
  persistHistoryLedger,
  recordHistoryBatch,
  recordHistoryChange,
  type HistoryRecordInput,
} from "./history-ledger";
import {
  applyLiveModelInventory,
  applyRelationshipDraft,
  cancelRelationshipDraft,
  clearModelSelectionIfPresent,
  fitModelCamera,
  isModelTable,
  modelRelDraft,
  proposeFieldRelationship,
  refreshModelAfterLayout,
  resetModelToDemoFixtures,
  syncModelFileBanner,
  wireModelStage,
  type ModelFieldRef,
} from "./model-stage";
import {
  applyCodeCalc,
  applyLiveCalcs,
  getCodeDraft,
  getToolInvocationLog,
  highlightCodeText,
  isFormulaToolId,
  loadHistoryForConnectedFile,
  openHistoryStageForChange,
  resetCalcsToDemoFixtures,
  recordToolInvocation,
  refreshCodeForConnectedFile,
  renderCurrentResult,
  resetCodeSessionForFileChange,
  resetHistoryStageUi,
  runFormulaTool,
  selectCodeRange,
  selectHistoryChange,
  setCodeDraft,
  tryBindNewCalcChat,
  tryDemoFormulaChat,
  undoViaBridge,
  wireCodeStage,
} from "./code-stage";
import { newChat, sendChatMessage, wireLocalChat } from "./dock-chat";
import { wireStandardsEditor } from "./standards-stage";
import {
  ingestToolInvocation,
  refreshEfficiencyDashboard,
  selectHealthTab,
  syncEfficiencySettingsFromUi,
  syncHealthChatSuggestions,
  updateSessionCostLabel,
} from "./health-efficiency";

bindSessionOpenerBase(SESSION_OPENER);

registerWorkbenchHooks({
  renderCurrentResult,
  refreshModelAfterLayout,
  syncHealthChatSuggestions,
  tryDemoFormulaChat,
  tryBindNewCalcChat,
});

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
      port: row.port != null ? String(row.port) : undefined,
      connection_string:
        row.connection_string != null
          ? String(row.connection_string)
          : row.connectionString != null
            ? String(row.connectionString)
            : undefined,
    });
  }
  return out;
}

type DiscoveryPayload = {
  ok?: boolean;
  mode?: string;
  projects?: unknown;
  empty?: boolean;
  message?: string | null;
  error?: string | null;
};

function applyDiscoveryPayload(raw: unknown): OpenProject[] {
  // Legacy array reply (older shell) — treat as projects only.
  if (Array.isArray(raw)) {
    const list = normalizeProjects(raw);
    setDiscoveryError(null);
    setDiscoveryMessage(null);
    if (pbiMode === "live") {
      setDiscoverySource(list.length ? "live" : "live");
      return list;
    }
    setDiscoverySource(list.length ? "bridge" : "demo");
    return list.length ? list : DEMO_OPEN_PROJECTS.slice();
  }
  const payload = (raw && typeof raw === "object" ? raw : {}) as DiscoveryPayload;
  const list = normalizeProjects(payload.projects);
  const err = payload.error != null ? String(payload.error) : null;
  const msg = payload.message != null ? String(payload.message) : null;
  setDiscoveryError(err);
  setDiscoveryMessage(msg);
  if (err || payload.ok === false) {
    setDiscoverySource("error");
    return [];
  }
  if (payload.mode === "demo" || pbiMode === "demo") {
    setDiscoverySource("demo");
    return list.length ? list : DEMO_OPEN_PROJECTS.slice();
  }
  if (payload.mode === "fake" || pbiMode === "fake") {
    setDiscoverySource("fake");
    return list;
  }
  setDiscoverySource("live");
  return list;
}

/** Prefer bridge `list_open_projects`; live mode never falls back to Contoso stand-ins. */
function discoverOpenProjects(): Promise<OpenProject[]> {
  const api = (window as any).pywebview && (window as any).pywebview.api;
  if (api && typeof api.list_open_projects === "function") {
    return Promise.resolve(api.list_open_projects()).then(
      (raw: unknown) => applyDiscoveryPayload(raw),
      (err: unknown) => {
        setDiscoverySource("error");
        setDiscoveryError(err instanceof Error ? err.message : "Discovery failed");
        setDiscoveryMessage(null);
        return pbiMode === "live" || pbiMode === "fake" ? [] : DEMO_OPEN_PROJECTS.slice();
      },
    );
  }
  if (pbiMode === "live" || pbiMode === "fake") {
    setDiscoverySource(pbiMode);
    setDiscoveryMessage("Open a model in Power BI Desktop");
    return Promise.resolve([]);
  }
  setDiscoverySource("demo");
  return Promise.resolve(openProjects.length ? openProjects.slice() : DEMO_OPEN_PROJECTS.slice());
}

function refreshOpenProjects(): Promise<OpenProject[]> {
  return discoverOpenProjects().then((projects) => {
    setOpenProjects(projects);
    renderProjectList(openProjects);
    syncConnectedFile({ refreshCode: false });
    syncDemoChrome();
    return projects;
  });
}

async function loadLiveModelData(): Promise<void> {
  if (pbiMode === "demo") {
    resetModelToDemoFixtures();
    resetCalcsToDemoFixtures();
    refreshCodeForConnectedFile();
    return;
  }
  const api = (window as any).pywebview && (window as any).pywebview.api;
  if (!api || typeof api.get_model_inventory !== "function") {
    setStatus("Model inventory unavailable — shell bridge missing");
    return;
  }
  try {
    const inv = await Promise.resolve(api.get_model_inventory());
    if (!inv || typeof inv !== "object") return;
    if ((inv as { demo?: boolean }).demo) {
      resetModelToDemoFixtures();
      resetCalcsToDemoFixtures();
      refreshCodeForConnectedFile();
      return;
    }
    if ((inv as { ok?: boolean }).ok === false) {
      const err = String((inv as { error?: string }).error || "Could not read the live model");
      setStatus(err);
      applyLiveModelInventory({ tables: [], edges: [], calcs: [] });
      applyLiveCalcs([]);
      refreshCodeForConnectedFile();
      return;
    }
    applyLiveModelInventory(inv as { tables?: unknown; edges?: unknown });
    applyLiveCalcs((inv as { calcs?: unknown }).calcs);
    refreshCodeForConnectedFile();
  } catch (err) {
    setStatus(err instanceof Error ? err.message : "Could not read the live model");
  }
}

async function connectBridgeToProject(project: OpenProject): Promise<boolean> {
  if (pbiMode === "demo") return true;
  const api = (window as any).pywebview && (window as any).pywebview.api;
  if (!api || typeof api.connect_open_project !== "function") return true;
  try {
    const result = await Promise.resolve(api.connect_open_project(project));
    if (result && typeof result === "object" && (result as { ok?: boolean }).ok === false) {
      setStatus(String((result as { error?: string }).error || "Connect failed"));
      return false;
    }
    return true;
  } catch (err) {
    setStatus(err instanceof Error ? err.message : "Connect failed");
    return false;
  }
}

function syncDemoChrome() {
  const badge = $("launch-demo-badge");
  const chrome = $("workbench-chrome");
  const isDemo = pbiMode === "demo";
  if (badge) badge.hidden = !isDemo;
  if (chrome) chrome.classList.toggle("is-demo-mode", isDemo);
  document.body.classList.toggle("is-demo-mode", isDemo);
  document.body.classList.toggle("is-live-mode", pbiMode === "live");
  document.body.classList.toggle("is-fake-mode", pbiMode === "fake");
}

function showSplash() {
  const splash = $("launch-splash");
  if (!splash || splashVisible || loadReady) return;
  splash.hidden = false;
  setSplashVisible(true);
  document.dispatchEvent(new CustomEvent("rune:splash", { detail: { visible: true } }));
}

function hideSplash() {
  const splash = $("launch-splash");
  if (splash) splash.hidden = true;
  if (splashVisible) {
    setSplashVisible(false);
    document.dispatchEvent(new CustomEvent("rune:splash", { detail: { visible: false } }));
  }
}

function clearSplashTimer() {
  if (splashTimer != null) {
    window.clearTimeout(splashTimer);
    setSplashTimer(null);
  }
}

function armSplashTimer() {
  clearSplashTimer();
  if (loadReady || sessionActive) return;
  if (splashThresholdMs <= 0) {
    showSplash();
    return;
  }
  setSplashTimer(
    window.setTimeout(() => {
      setSplashTimer(null);
      if (!loadReady) showSplash();
    }, splashThresholdMs),
  );
}

function renderProjectList(projects: OpenProject[]) {
  const list = $("launch-project-list");
  const empty = $("launch-projects-empty");
  const errorEl = $("launch-projects-error");
  const hint = $("launch-projects-hint");
  const launch = $("launch-session") as HTMLButtonElement | null;
  if (!list) return;

  list.replaceChildren();
  const hasError = discoverySource === "error" || !!discoveryError;
  if (errorEl) {
    errorEl.hidden = !hasError;
    errorEl.textContent = hasError ? discoveryError || "Discovery failed" : "";
  }
  if (hint) {
    if (hasError) {
      hint.textContent = "Could not list open Desktop models.";
    } else if (pbiMode === "demo" || discoverySource === "demo") {
      hint.textContent = discoveryMessage || "Demo list — Contoso stand-ins (not live Desktop).";
    } else if (pbiMode === "fake" || discoverySource === "fake") {
      hint.textContent = discoveryMessage || "Fake Desktop list (Contoso offline).";
    } else if (!projects.length) {
      hint.textContent = "No model found in Power BI Desktop.";
    } else {
      hint.textContent = discoveryMessage || "Projects open in Power BI Desktop.";
    }
  }

  if (!projects.length) {
    if (empty) {
      empty.hidden = hasError;
      empty.textContent = discoveryMessage || "Open a model in Power BI Desktop";
    }
    setSelectedProjectId(null);
    if (launch) launch.disabled = true;
    syncDemoChrome();
    return;
  }
  if (empty) empty.hidden = true;

  if (!selectedProjectId || !projects.some((p) => p.id === selectedProjectId)) {
    setSelectedProjectId(projects[0].id);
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
      setSelectedProjectId(project.id);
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
  syncDemoChrome();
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

  setSelectedProjectId(project.id);
  hideSplash();
  hideWelcome();
  clearSplashTimer();

  const chrome = $("workbench-chrome");
  if (chrome) chrome.hidden = false;
  document.body.classList.remove("launch-boot");
  document.body.classList.add("session-active");
  setSessionActive(true);
  syncDemoChrome();

  const log = $("log");
  if (log) log.replaceChildren();
  // One session file everywhere: composer + Code dock follow the launch pick.
  syncConnectedFile({ refreshCode: false });
  void (async () => {
    const connected = await connectBridgeToProject(project);
    if (!connected) return;
    await loadLiveModelData();
    refreshCodeForConnectedFile();
  })();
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
  setLoadReady(true);
  clearSplashTimer();
  hideSplash();
  if (sessionActive) return;
  showWelcome();
  void refreshOpenProjects();
}

function wireLaunch() {
  $("launch-tutorial")?.addEventListener("click", () => {
    setStatus("Tutorial stub — we’ll build this out later");
    document.dispatchEvent(new CustomEvent("rune:tutorial-stub"));
  });
  $("launch-session")?.addEventListener("click", () => {
    launchSession();
  });
  $("launch-projects-refresh")?.addEventListener("click", () => {
    setStatus("Refreshing open models…");
    void refreshOpenProjects().then(() => setStatus("Choose a project"));
  });
  armSplashTimer();
}


/** Keep launch pick, band session-file select, and stage docks on one session file. */
function syncConnectedFile(opts?: { refreshCode?: boolean }) {
  const select = $("session-file") as HTMLSelectElement | null;
  if (select) {
    // Live/fake: never invent Contoso options. Demo may fall back to stand-ins.
    const projects =
      openProjects.length || pbiMode === "live" || pbiMode === "fake"
        ? openProjects
        : DEMO_OPEN_PROJECTS;
    const ids = new Set(projects.map((p) => p.id));
    if (!selectedProjectId || !ids.has(selectedProjectId)) {
      setSelectedProjectId(projects[0]?.id || null);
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
  syncDemoChrome();
  if (opts?.refreshCode !== false) refreshCodeForConnectedFile();
}

function syncConnectionChrome() {
  const word = $("session-connection-word");
  const light = $("session-connection-light");
  const wrap = $("session-connection");
  const select = $("session-file") as HTMLSelectElement | null;
  const project = openProjects.find((p) => p.id === selectedProjectId) || null;
  if (wrap) wrap.classList.remove("is-switching");
  if (word) word.textContent = project ? "Connected" : "No file";
  if (light) {
    light.title = project ? "Connected · " + project.name : "No connected file";
  }
  if (select) {
    select.title = project
      ? "Connected · " + project.name + " — choose another file"
      : "Connect a Power BI file";
  }
  syncModelFileBanner();
  syncBandChromeDensity();
}

/** Full AI/session reset when the connected file changes. */
function connectSessionFile(projectId: string): boolean {
  const project = openProjects.find((p) => p.id === projectId) || null;
  if (!project) return false;
  const wrap = $("session-connection");
  const word = $("session-connection-word");
  if (wrap) wrap.classList.add("is-switching");
  if (word) word.textContent = "Connecting";

  setSelectedProjectId(project.id);
  resetCodeSessionForFileChange();
  clearModelSelectionIfPresent();
  syncConnectedFile({ refreshCode: false });
  void (async () => {
    const connected = await connectBridgeToProject(project);
    if (!connected) return;
    await loadLiveModelData();
    refreshCodeForConnectedFile();
  })();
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

function wireSessionFileSelect() {
  const sessionFile = $("session-file") as HTMLSelectElement | null;
  if (!sessionFile) return;
  syncConnectedFile({ refreshCode: false });
  sessionFile.addEventListener("change", () => {
    const next = sessionFile.value;
    if (!next || next === selectedProjectId) return;
    connectSessionFile(next);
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
      setPendingPropose(null);
      hidePropose();
      switchStage(next);
      setPose("celebrating");
      window.setTimeout(() => setPose("idle"), 900);
    }
  });
  $("propose-dismiss")?.addEventListener("click", () => {
    setPendingPropose(null);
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
          setPendingPropose(null);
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
    pbiMode?: "demo" | "fake" | "live";
    discoveryHint?: string;
    skipLaunch?: boolean;
    splashThresholdMs?: number;
    readyDelayMs?: number;
    openProjects?: OpenProject[];
  }) => {
    if (typeof settings.splashThresholdMs === "number" && settings.splashThresholdMs >= 0) {
      setSplashThresholdMs(settings.splashThresholdMs);
    }

    if (settings.pbiMode === "demo" || settings.pbiMode === "fake" || settings.pbiMode === "live") {
      setPbiMode(settings.pbiMode);
      setDemoMode(settings.pbiMode === "demo");
    } else if (typeof settings.demo === "boolean") {
      setDemoMode(settings.demo);
      setPbiMode(settings.demo ? "demo" : "live");
    } else if (settings.demo !== false) {
      setDemoMode(true);
      setPbiMode("demo");
    }

    if (typeof settings.discoveryHint === "string") {
      setDiscoveryMessage(settings.discoveryHint);
    }

    if (Array.isArray(settings.openProjects) && settings.openProjects.length) {
      setOpenProjects(normalizeProjects(settings.openProjects));
      setDiscoverySource(pbiMode === "demo" ? "demo" : "config");
    } else if (pbiMode === "demo") {
      setOpenProjects(DEMO_OPEN_PROJECTS.slice());
      setDiscoverySource("demo");
    } else {
      setOpenProjects([]);
      setDiscoverySource(pbiMode);
    }
    syncDemoChrome();
    syncConnectedFile({ refreshCode: false });

    const finishReady = () => {
      if (settings.auto || settings.skipLaunch) {
        setLoadReady(true);
        clearSplashTimer();
        hideSplash();
        hideWelcome();
        void refreshOpenProjects().then((projects) => {
          const first = projects[0] || (pbiMode === "demo" ? DEMO_OPEN_PROJECTS[0] : null);
          if (!first) {
            showWelcome();
            setStatus(pbiMode === "demo" ? "Choose a project" : "Open a model in Power BI Desktop");
            setPose("idle");
            return;
          }
          setSelectedProjectId(first.id);
          launchSession(first.id);
          setStatus("Ready.");
          setPose("idle");
          if (settings.auto) runAutoDemo();
        });
        return;
      }
      markLoadReady();
      setPose("idle");
    };

    setConfigureOwnsReady(true);
    const delay = typeof settings.readyDelayMs === "number" ? Math.max(0, settings.readyDelayMs) : 0;
    // force-splash / screenshot path: hold readiness and (re)arm the hover splash
    if (delay > 0 && !settings.auto && !settings.skipLaunch) {
      setLoadReady(false);
      setSessionActive(false);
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
wireBandChromeDensity();
wireLocalChat();
wireSessionFileSelect();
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
