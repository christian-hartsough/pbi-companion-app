// Workbench shell around Rune: stage host + propose/switch API (ADR-0006 IIFE, file://).
// Chat entry points stay at interface/chat; this page is the one-composition scaffold.

type StageId = "chat" | "model" | "health" | "history";
type PoseId = "idle" | "casting" | "celebrating" | "busy";

const STAGES: StageId[] = ["chat", "model", "health", "history"];
const STAGE_MS = 200;

const $ = (id: string) => document.getElementById(id);

function isStage(value: string): value is StageId {
  return (STAGES as string[]).includes(value);
}

let current: StageId = "chat";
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
  setStatus("Stage: " + id.charAt(0).toUpperCase() + id.slice(1));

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
      "Rune suggests " + id.charAt(0).toUpperCase() + id.slice(1) +
      (reason ? " — " + String(reason).slice(0, 120) : "") + ".";
  }
  const toast = $("propose-toast");
  if (toast) toast.classList.add("is-visible");
  setPose("casting");
  document.dispatchEvent(new CustomEvent("rune:propose-stage", { detail: { stage: id, reason: reason || null } }));
  return true;
}

function openSettings() {
  const backdrop = $("settings-backdrop");
  if (backdrop) backdrop.classList.add("is-open");
}

function closeSettings() {
  const backdrop = $("settings-backdrop");
  if (backdrop) backdrop.classList.remove("is-open");
}

// Local chat placeholder until the full chat bridge is mounted on this composition.
function wireLocalChat() {
  const input = $("input") as HTMLTextAreaElement | null;
  const send = $("send") as HTMLButtonElement | null;
  const log = $("log");
  if (!input || !send || !log) return;

  function append(role: "user" | "assistant", text: string) {
    const bubble = document.createElement("div");
    bubble.className = "bubble " + role;
    bubble.textContent = text;
    log!.appendChild(bubble);
    log!.scrollTop = log!.scrollHeight;
  }

  function sendMessage() {
    const text = String(input!.value || "").trim();
    if (!text) return;
    input!.value = "";
    append("user", text);
    setPose("busy");
    setStatus("Rune is thinking…");
    // Prefer real bridge when the shell has exposed pywebview.api.send.
    const api = (window as any).pywebview && (window as any).pywebview.api;
    if (api && typeof api.send === "function") {
      Promise.resolve(api.send(text)).then(
        (reply: any) => {
          if (reply && reply.ok === false) {
            append("assistant", "Not sent: " + (reply.reason || "refused"));
            setPose("idle");
            setStatus("Ready.");
          }
        },
        () => {
          setPose("idle");
          setStatus("Ready.");
        },
      );
      return;
    }
    window.setTimeout(() => {
      append(
        "assistant",
        "Scaffold reply (offline page). Launch with python -m shell.workbench --demo for the bridge.",
      );
      setPose("idle");
      setStatus("Ready.");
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

function wireChrome() {
  navButtons().forEach((btn) => {
    btn.addEventListener("click", () => {
      const stage = btn.getAttribute("data-stage") || "";
      if (isStage(stage)) switchStage(stage);
    });
  });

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
      closeSettings();
      hidePropose();
    }
  });
}

const workbench = {
  stages: STAGES.slice(),
  getStage: () => current,
  switchStage: (id: string) => (isStage(id) ? switchStage(id) : false),
  proposeStage: (id: string, reason?: string) => (isStage(id) ? proposeStage(id, reason) : false),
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
        proposeStage("model", "Workshop a measure");
        window.setTimeout(() => {
          if (pendingPropose === "model") {
            pendingPropose = null;
            hidePropose();
            switchStage("model");
            setPose("celebrating");
          }
          window.setTimeout(() => {
            setPose("idle");
            const api = (window as any).pywebview && (window as any).pywebview.api;
            if (api && typeof api.finish === "function") {
              setStatus("Finished. The window closes by itself.");
              api.finish({ ui: "workbench", stage: current });
            }
          }, 600);
        }, 700);
      }, 500);
    }
  },
};

(window as any).workbench = workbench;
// Agent / Python hook alias used by shell run_js.
(window as any).runeWorkbench = workbench;

wireChrome();
wireLocalChat();

// Hide inactive stages for a11y; CSS handles the crossfade for the active one.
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

// Offline / file:// open without the shell: still usable.
if (!(window as any).pywebview) {
  setStatus("Scaffold · open via shell for the live bridge");
}
