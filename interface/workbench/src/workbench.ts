// Workbench shell: launch entry → Rune band + stages + takeover (ADR-0006 IIFE).
// Launch: splash only if load ≥ threshold; then Rune greeting + open projects →
// Launch session opens full-size Rune takeover with persona opener (docs/rune-persona.md).

import { SESSION_OPENER } from "./session-opener.generated";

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
const STAGE_MS = 200;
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

function applyNav(id: StageId) {
  navButtons().forEach((btn) => {
    const stage = btn.getAttribute("data-stage");
    if (stage === id) btn.setAttribute("aria-current", "page");
    else btn.removeAttribute("aria-current");
  });
}

function switchStage(id: StageId, opts?: { force?: boolean }): boolean {
  if (!isStage(id)) return false;
  if (id === current && !opts?.force) return true;
  if (switching) return false;
  if (takeover) exitTakeover();
  switching = true;
  const from = stageEl(current);
  const to = stageEl(id);
  if (!to) {
    switching = false;
    return false;
  }

  hidePropose();
  pendingPropose = null;

  to.removeAttribute("hidden");
  void to.offsetWidth;
  if (from && from !== to) from.classList.remove("is-active");
  to.classList.add("is-active");
  applyNav(id);
  current = id;
  lastStageBeforeTakeover = id;
  setStatus("Stage: " + labelOf(id));

  const done = () => {
    if (from && from !== to) from.setAttribute("hidden", "");
    switching = false;
    document.dispatchEvent(new CustomEvent("rune:stage", { detail: { stage: id } }));
  };

  if (reduceMotion || !from || from === to) {
    done();
    return true;
  }
  window.setTimeout(done, STAGE_MS);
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

function enterTakeover() {
  if (takeover) return;
  lastStageBeforeTakeover = current;
  takeover = true;
  document.body.classList.add("rune-takeover-active");
  const bar = document.querySelector(".takeover-bar") as HTMLElement | null;
  if (bar) bar.hidden = false;
  const btn = $("rune-takeover");
  if (btn) btn.setAttribute("aria-pressed", "true");
  setStatus("Chat with Rune");
  setPose("idle");
  ($("input") as HTMLTextAreaElement | null)?.focus();
  document.dispatchEvent(new CustomEvent("rune:takeover", { detail: { active: true } }));
}

function exitTakeover() {
  if (!takeover) return;
  takeover = false;
  document.body.classList.remove("rune-takeover-active");
  const bar = document.querySelector(".takeover-bar") as HTMLElement | null;
  if (bar) bar.hidden = true;
  const btn = $("rune-takeover");
  if (btn) btn.setAttribute("aria-pressed", "false");
  const resume = lastStageBeforeTakeover;
  applyNav(resume);
  setStatus("Stage: " + labelOf(resume));
  document.dispatchEvent(new CustomEvent("rune:takeover", { detail: { active: false, stage: resume } }));
}

function openSettings() {
  const backdrop = $("settings-backdrop");
  if (backdrop) backdrop.classList.add("is-open");
}

function closeSettings() {
  const backdrop = $("settings-backdrop");
  if (backdrop) backdrop.classList.remove("is-open");
}

function appendBubble(role: "user" | "assistant", text: string) {
  const log = $("log");
  if (!log) return;
  const bubble = document.createElement("div");
  bubble.className = "bubble " + role;
  bubble.textContent = text;
  log.appendChild(bubble);
  log.scrollTop = log.scrollHeight;
}

function newChat() {
  const log = $("log");
  if (!log) return;
  const project = openProjects.find((p) => p.id === selectedProjectId) || null;
  log.replaceChildren();
  appendBubble("assistant", sessionOpenerFor(project));
  setPose("idle");
  setStatus(takeover ? "New chat · with Rune" : "New chat");
  document.dispatchEvent(new CustomEvent("rune:new-chat"));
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
  if (log) {
    log.replaceChildren();
    appendBubble("assistant", sessionOpenerFor(project));
  }
  // Owner-locked: Launch session opens full-size Rune chat (takeover), not Standards-first.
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

function wireLocalChat() {
  const input = $("input") as HTMLTextAreaElement | null;
  const send = $("send") as HTMLButtonElement | null;
  if (!input || !send) return;

  function sendMessage() {
    const text = String(input!.value || "").trim();
    if (!text) return;
    input!.value = "";
    appendBubble("user", text);
    setPose("busy");
    setStatus("Rune is thinking…");
    const api = (window as any).pywebview && (window as any).pywebview.api;
    if (api && typeof api.send === "function") {
      Promise.resolve(api.send(text)).then(
        (reply: any) => {
          if (reply && reply.ok === false) {
            appendBubble("assistant", "Not sent: " + (reply.reason || "refused"));
            setPose("idle");
            setStatus(takeover ? "Chat with Rune" : "Ready.");
          }
        },
        () => {
          setPose("idle");
          setStatus(takeover ? "Chat with Rune" : "Ready.");
        },
      );
      return;
    }
    window.setTimeout(() => {
      appendBubble(
        "assistant",
        "Scaffold reply (offline page). Launch with python -m shell.workbench --demo for the bridge.",
      );
      setPose("idle");
      setStatus(takeover ? "Chat with Rune" : "Ready.");
    }, 350);
  }

  send.addEventListener("click", sendMessage);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  });
}

function wireCodeStage() {
  const kind = $("code-kind") as HTMLSelectElement | null;
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  const copyM = $("copy-m");
  const samples: Record<string, string> = {
    "dax-measure": "Sales Amount =\nSUM ( 'Fact Sales'[Amount] )",
    "dax-column": "Margin % =\nDIVIDE ( [Sales Amount] - [Cost Amount], [Sales Amount] )",
    "power-query-m":
      "let\n    Source = Excel.Workbook(File.Contents(\"Contoso.xlsx\"), null, true),\n    Sales = Source{[Item=\"Sales\",Kind=\"Sheet\"]}[Data]\nin\n    Sales",
  };
  kind?.addEventListener("change", () => {
    if (!draft || !kind) return;
    draft.value = samples[kind.value] || draft.value;
  });
  copyM?.addEventListener("click", () => {
    if (!draft) return;
    const text = draft.value;
    const nav = navigator as any;
    if (nav.clipboard && typeof nav.clipboard.writeText === "function") {
      nav.clipboard.writeText(text).then(
        () => setStatus("Copied to clipboard"),
        () => setStatus("Copy failed — select and copy manually"),
      );
    } else {
      draft.select();
      setStatus("Select and copy (clipboard API unavailable on file://)");
    }
  });
}

function wireChrome() {
  navButtons().forEach((btn) => {
    btn.addEventListener("click", () => {
      const stage = btn.getAttribute("data-stage") || "";
      if (isStage(stage)) switchStage(stage);
    });
  });

  $("rune-takeover")?.addEventListener("click", () => {
    if (takeover) exitTakeover();
    else enterTakeover();
  });
  $("close-takeover")?.addEventListener("click", exitTakeover);
  $("new-chat")?.addEventListener("click", newChat);
  $("open-settings")?.addEventListener("click", openSettings);
  $("settings-close")?.addEventListener("click", closeSettings);
  $("settings-done")?.addEventListener("click", closeSettings);
  $("settings-backdrop")?.addEventListener("click", (e) => {
    if (e.target === $("settings-backdrop")) closeSettings();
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
      if (takeover) {
        exitTakeover();
        return;
      }
      closeSettings();
      hidePropose();
    }
  });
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
  switchStage: (id: string) => (isStage(id) ? switchStage(id) : false),
  proposeStage: (id: string, reason?: string) => (isStage(id) ? proposeStage(id, reason) : false),
  enterTakeover,
  exitTakeover,
  newChat,
  launchSession: (projectId?: string) => launchSession(projectId),
  markLoadReady,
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
    const mode = $("mode");
    if (mode) {
      mode.textContent =
        (settings.auto ? "Automatic" : "Hands-on") +
        " · workbench" +
        (settings.page === "strict" ? " · strict page policy" : "");
      mode.hidden = false;
    }
    const instructions = $("instructions");
    if (instructions && !settings.auto) instructions.hidden = false;

    if (typeof settings.splashThresholdMs === "number" && settings.splashThresholdMs >= 0) {
      splashThresholdMs = settings.splashThresholdMs;
    }

    if (Array.isArray(settings.openProjects) && settings.openProjects.length) {
      openProjects = normalizeProjects(settings.openProjects);
      discoverySource = "config";
    } else if (settings.demo !== false) {
      openProjects = DEMO_OPEN_PROJECTS.slice();
      discoverySource = "demo";
    }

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

wireLaunch();
wireChrome();
wireLocalChat();
wireCodeStage();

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
