// Workbench shell around Rune: stage host + propose/switch + takeover (ADR-0006 IIFE).
// Rune band stays in front; shared chat across stages; takeover is not a stage.

type StageId = "standards" | "model" | "code" | "history" | "canvas" | "health";
type PoseId = "idle" | "casting" | "celebrating" | "busy";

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
const WELCOME =
  "Hi — I'm Rune. I stay on top while you work. Use Talk to Rune for full-screen brainstorm; New chat clears this log.";
const STAGE_MS = 200;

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

function enterTakeover() {
  if (takeover) return;
  lastStageBeforeTakeover = current;
  takeover = true;
  document.body.classList.add("rune-takeover-active");
  const bar = document.querySelector(".takeover-bar") as HTMLElement | null;
  if (bar) bar.hidden = false;
  const btn = $("rune-takeover");
  if (btn) btn.setAttribute("aria-pressed", "true");
  setStatus("Chat / brainstorm");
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
  log.replaceChildren();
  appendBubble("assistant", WELCOME);
  setPose("idle");
  setStatus(takeover ? "New chat · brainstorm" : "New chat");
  document.dispatchEvent(new CustomEvent("rune:new-chat"));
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
            setStatus(takeover ? "Chat / brainstorm" : "Ready.");
          }
        },
        () => {
          setPose("idle");
          setStatus(takeover ? "Chat / brainstorm" : "Ready.");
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
      setStatus(takeover ? "Chat / brainstorm" : "Ready.");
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

const workbench = {
  stages: STAGES.slice(),
  getStage: () => current,
  isTakeover: () => takeover,
  switchStage: (id: string) => (isStage(id) ? switchStage(id) : false),
  proposeStage: (id: string, reason?: string) => (isStage(id) ? proposeStage(id, reason) : false),
  enterTakeover,
  exitTakeover,
  newChat,
  setPose: (pose: string) => {
    if (pose === "idle" || pose === "casting" || pose === "celebrating" || pose === "busy") {
      setPose(pose);
      return true;
    }
    return false;
  },
  openSettings,
  closeSettings,
  configure: (settings: { auto?: boolean; page?: string }) => {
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
    setStatus("Ready.");
    setPose("idle");
    if (settings.auto) {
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
  },
};

(window as any).workbench = workbench;
(window as any).runeWorkbench = workbench;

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

if (!(window as any).pywebview) {
  setStatus("Scaffold · open via shell for the live bridge");
}
