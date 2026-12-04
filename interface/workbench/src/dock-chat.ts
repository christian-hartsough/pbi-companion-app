/** Rune dock chat: thinking UI, AG-UI bridge, local/demo send path. */

import { $ } from "./dom";
import { MAINTENANCE_PLAN_PROMPT } from "./model-health";
import { isStage, type PoseId, type StageId } from "./workbench-types";
import {
  apiCall,
  closeDockMenus,
  current,
  demoMode,
  efficiencyPrefs,
  enterTakeover,
  exitTakeover,
  lastStageBeforeTakeover,
  openProjects,
  registerWorkbenchHooks,
  reduceMotion,
  selectedProjectId,
  sessionOpenerFor,
  setPose,
  setStatus,
  switchStage,
  syncExpandControl,
  tryBindNewCalcChat,
  tryDemoFormulaChat,
  takeover,
  takeoverChatting,
  setTakeoverChatting,
  setLastStageBeforeTakeover,
} from "./workbench-runtime";
import {
  refreshEfficiencyDashboard,
  updateSessionCostLabel,
} from "./health-efficiency";

export let thinkingTimer: number | null = null;
export let thinkingRotateTimer: number | null = null;
export let thinkingTimeout: number | null = null;
export let thinkingToken = 0;
export const THINKING_MESSAGES = [
  "Consulting the Contoso star schema…",
  "Tracing relationships…",
  "Checking filter context…",
  "Sharpening the crystal…",
  "Weighing Standards…",
  "Almost there…",
];
export const THINKING_TIMEOUT_MS = 18000;

export const TAKEOVER_STARTERS: { id: string; label: string; prompt: string; stage?: StageId }[] = [
  { id: "app-tour", label: "App tour", prompt: "App tour" },
  { id: "workshop-calc", label: "Workshop a calc", prompt: "Workshop a calc", stage: "code" },
  { id: "review-model", label: "Review data model", prompt: "Review data model", stage: "model" },
  { id: "health-check", label: "Health Check", prompt: "Health Check", stage: "health" },
];
export const CHAT_SUGGESTION_PROMPTS = [
  "Generate a maintenance plan for this Contoso model from the current Model Health audit. Separate safe Rune-can-act fixes from items that need my decision. Preview every write and wait for approval — do not delete or rename anything automatically.",
  "Create a % of total sales measure",
  "Explain this Sales Amount measure",
  "Check Standards on the open calc",
] as const;

export const CHAT_ACTION_CARDS: { label: string; prompt: string; icon: string }[] = [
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

export function clearThinkingTimers() {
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

export function removeThinkingRow() {
  document.querySelectorAll(".msg.is-thinking").forEach((row) => row.remove());
}

export function finishThinking(opts?: { status?: string; pose?: PoseId }) {
  clearThinkingTimers();
  removeThinkingRow();
  setPose(opts?.pose || "idle");
  setStatus(opts?.status || (takeover ? "Chat with Rune" : "Ready."));
}

export function startThinking(opts?: { armTimeout?: boolean; status?: string }) {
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

export function appendBubble(role: "user" | "assistant", text: string, opts?: { actions?: boolean }) {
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

export type UsageFooterPayload = {
  collapsed?: {
    visible?: boolean;
    calculated_cost_label?: string;
    savings_label?: string | null;
    pending?: boolean;
    local_only?: boolean;
  };
  details?: Record<string, unknown>;
};

export function attachUsageFooter(after: HTMLElement, footer: UsageFooterPayload | null | undefined) {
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

/** Live AG-UI tool-call cache (name + args) for approval cards. */
export const liveToolCalls = new Map<string, { name: string; args: string }>();
export const liveCallBoxes = new Map<string, HTMLElement>();
export let approvalPending = false;

export function resetLiveApprovalState() {
  approvalPending = false;
  liveToolCalls.clear();
  liveCallBoxes.clear();
}

export function latestRealAssistantBubble(): HTMLElement | null {
  // Prefer the latest non-thinking assistant bubble — querySelector(":last-of-type") can
  // hit the thinking spinner bubble and the footer disappears when that row is removed.
  const log = $("log");
  if (!log) return null;
  const nodes = log.querySelectorAll(".bubble.assistant:not(.thinking-bubble)");
  return nodes.length ? (nodes[nodes.length - 1] as HTMLElement) : null;
}

export function describeToolChange(args: Record<string, unknown> | null): string {
  const name = args && args.name ? "\u201c" + String(args.name) + "\u201d" : "";
  const what = ((args && args.operation) || "change") + " measure " + name;
  const base = String(what).charAt(0).toUpperCase() + String(what).slice(1);
  return base + (args && args.table ? " in table " + String(args.table) : "") + ".";
}

export function parseToolArgs(text: string): Record<string, unknown> | null {
  try {
    const parsed = JSON.parse(text);
    return parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}

export function showLiveToolCall(toolCallId: string) {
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

export function showLiveApprovalCard(interrupt: any) {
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

export function handleWorkbenchBridgeEvent(ev: any) {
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

export const chatBridgeBatch: { receive(batch: unknown): void } = {
  receive(batch: unknown) {
    const items = Array.isArray(batch) ? batch : [];
    for (const item of items) {
      const ev = item && typeof item === "object" && "event" in (item as any) ? (item as any).event : item;
      handleWorkbenchBridgeEvent(ev);
    }
  },
};
(window as any).chatBridge = chatBridgeBatch;

export function newChat() {
  const log = $("log");
  if (!log) return;
  clearThinkingTimers();
  thinkingToken += 1;
  // Drop any open approval lock / tool-call caches — the card DOM is gone with the log.
  resetLiveApprovalState();
  const project = openProjects.find((p) => p.id === selectedProjectId) || null;
  log.replaceChildren();
  setTakeoverChatting(false);
  if (takeover) {
    syncExpandControl();
  } else {
    appendBubble("assistant", sessionOpenerFor(project), { actions: true });
  }
  setPose("idle");
  setStatus(takeover ? "New chat · with Rune" : "New chat");
  document.dispatchEvent(new CustomEvent("rune:new-chat"));
}

export function offlineStarterReply(text: string): string | null {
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

export function completeLocalChatReply(text: string, starter?: (typeof TAKEOVER_STARTERS)[number]) {
  const token = thinkingToken;
  thinkingTimer = window.setTimeout(() => {
    if (token !== thinkingToken) return;
    if (starter?.stage && isStage(starter.stage)) {
      setLastStageBeforeTakeover(starter.stage);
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

export function hasLiveChatBridge(): boolean {
  const bridge = (window as any).chatBridge;
  return !!(bridge && typeof bridge.receive === "function");
}

export function sendChatMessage(raw: string) {
  const text = String(raw || "").trim();
  if (!text || approvalPending) return;
  const input = $("input") as HTMLTextAreaElement | null;
  if (input) input.value = "";
  if (takeover && !takeoverChatting) {
    setTakeoverChatting(true);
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
    setLastStageBeforeTakeover(starter.stage);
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
export function wireLocalChat() {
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
}

registerWorkbenchHooks({
  appendBubble,
  sendChatMessage,
});

