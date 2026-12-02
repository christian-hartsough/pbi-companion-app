// Product chat page (from the window-shell spike's custom page).
// - Assistant text is markdown via renderAssistantMarkdown: raw HTML shown as text (row 42); links are never <a href>
//   so a prompt-injected URL cannot navigate the WebView off file://. DOMPurify forbids leftover anchors.
// - A proposed change shows where the model proposed it; when the run pauses on it, the approval card appears with
//   Approve and Decline, and the answer goes straight to Python's respond() with the fingerprint the card showed.
import { createBridge } from "./bridge";
import { renderAssistantMarkdown } from "./markdown";
import { startPage } from "./page";

const bridge = createBridge();
const $ = (id) => document.getElementById(id);
const log = $("log"), input = $("input"), sendButton = $("send");
let busy = false, waitingCard = false;

const page = startPage(bridge, {
  name: "custom",
  sendMessage: (text) => sendMessage(text),
  thread: () => log,
  newestCard: () => { const all = log.querySelectorAll("[data-card]"); return all[all.length - 1] || null; }
});

// Defense in depth: even if an <a> slips into the DOM, a click must not navigate the WebView.
document.addEventListener("click", (event) => {
  const target = event.target as Element | null;
  const anchor = target && target.closest ? target.closest("a[href]") : null;
  if (anchor) {
    event.preventDefault();
    event.stopPropagation();
  }
}, true);

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) { node.className = className; }
  if (text !== undefined && text !== null) { node.textContent = text; }
  return node;
}
function nearBottom() { return log.scrollHeight - log.scrollTop - log.clientHeight < 48; }
function follow(stick) { if (stick) { log.scrollTop = log.scrollHeight; } }
function setBusy(value) { busy = value; sendButton.disabled = busy || waitingCard; }

// Markdown, drawn at most once per animation frame per message while it streams.
const messages = new Map();  // message ID -> { node, text, scheduled }
function draw(message) {
  message.scheduled = false;
  const stick = nearBottom();
  message.node.innerHTML = renderAssistantMarkdown(message.text);
  follow(stick);
}
function addText(id, delta) {
  let message = messages.get(id);
  if (!message) {
    message = { node: el("div", "bubble assistant md"), text: "", scheduled: false };
    messages.set(id, message);
    log.appendChild(message.node);
  }
  message.text += delta;
  if (!message.scheduled) {
    message.scheduled = true;
    window.requestAnimationFrame(() => draw(message));
  }
}

const callBoxes = new Map();  // tool call ID -> its box
function describe(args) {
  const name = args && args.name ? "\u201c" + args.name + "\u201d" : "";
  const what = ((args && args.operation) || "change") + " measure " + name;
  return what.charAt(0).toUpperCase() + what.slice(1) + (args && args.table ? " in table " + args.table : "") + ".";
}
function parseArgs(text) { try { return JSON.parse(text); } catch (error) { return null; } }

function showCall(id) {
  const call = bridge.calls.get(id) || { name: "?", args: "" };
  const args = parseArgs(call.args);
  const box = el("div", "call");
  box.appendChild(el("div", "call-title", "Proposed change: " + call.name));
  box.appendChild(el("pre", "call-args", args ? JSON.stringify(args, null, 2) : call.args));
  log.appendChild(box);
  callBoxes.set(id, box);
}

function showCard(interrupt) {
  waitingCard = true;
  setBusy(false);
  const call = bridge.calls.get(interrupt.toolCallId) || { name: "?", args: "" };
  const args = parseArgs(call.args);
  const digest = (interrupt.metadata || {}).args_digest || "";
  const card = el("section", "card");
  card.setAttribute("data-card", "");
  card.appendChild(el("h3", null, "Approve this change?"));
  card.appendChild(el("p", null, describe(args)));
  card.appendChild(el("pre", "call-args", args ? JSON.stringify(args, null, 2) : call.args));
  card.appendChild(el("p", "fingerprint", "Fingerprint of this exact change: " + digest.slice(0, 16)));
  const reason = el("input", "reason");
  reason.type = "text";
  reason.placeholder = "Reason, if you decline (optional)";
  card.appendChild(reason);
  const row = el("div", "buttons");
  const approve = el("button", "approve", "Approve");
  const decline = el("button", "decline", "Decline");
  approve.setAttribute("data-approve", "");
  decline.setAttribute("data-decline", "");
  row.appendChild(approve);
  row.appendChild(decline);
  card.appendChild(row);
  const outcome = el("p", "outcome", "");
  card.appendChild(outcome);
  const box = callBoxes.get(interrupt.toolCallId);
  (box || log).appendChild(card);
  follow(true);

  function answer(approved) {
    approve.disabled = decline.disabled = reason.disabled = true;
    const why = approved ? null : (reason.value.trim() || page.autoReason || "Declined in the window.");
    page.answered(interrupt.toolCallId, approved, why);
    card.dataset.answered = approved ? "approve" : "decline";
    bridge.respond(interrupt.id, approved, digest, why).then((reply) => {
      if (reply && reply.ok === false) {
        page.refused(reply.reason);
        outcome.textContent = "Not accepted: " + reply.reason;
        approve.disabled = decline.disabled = reason.disabled = false;
      }
    }, () => {});
  }
  approve.addEventListener("click", () => answer(true));
  decline.addEventListener("click", () => answer(false));
}

bridge.subscribe((ev) => {
  const stick = nearBottom();
  if (ev.type === "RUN_STARTED") { setBusy(true); }
  else if (ev.type === "TEXT_MESSAGE_CONTENT") { addText(ev.messageId, ev.delta || ""); return; }
  else if (ev.type === "TOOL_CALL_END") { showCall(ev.toolCallId); }
  else if (ev.type === "TOOL_CALL_RESULT") {
    const text = typeof ev.content === "string" ? ev.content : JSON.stringify(ev.content);
    const box = callBoxes.get(ev.toolCallId);
    const card = box && box.querySelector("[data-card]");
    if (card) { card.remove(); }  // answered: the call keeps only its result, as on the assistant-ui page
    (box || log).appendChild(el("p", "outcome", "Result: " + text));
    waitingCard = false;
  } else if (ev.type === "RUNE_USAGE") {
    // Phase 1: compact usage footer under the latest assistant bubble (metadata only).
    // Do not clear waitingCard/busy — RUNE_USAGE often arrives after RUN_FINISHED; clearing
    // here would unlock the composer while an approval interrupt is still pending.
    const collapsed = (ev.footer && ev.footer.collapsed) || {};
    if (collapsed.visible !== false) {
      const wrap = el("div", "usage-footer");
      const line = el(
        "div",
        "note",
        (collapsed.calculated_cost_label || "Pricing unavailable") +
          (collapsed.savings_label ? " · " + collapsed.savings_label : "") +
          " · Usage details",
      );
      wrap.appendChild(line);
      log.appendChild(wrap);
    }
  } else if (ev.type === "RUN_FINISHED") {
    const outcome = ev.outcome || {};
    if (outcome.type === "interrupt" && outcome.interrupts && outcome.interrupts.length) { showCard(outcome.interrupts[0]); }
    else { waitingCard = false; setBusy(false); }
  } else if (ev.type === "RUN_ERROR") {
    log.appendChild(el("div", "note", "Error: " + ev.message));
    waitingCard = false;
    setBusy(false);
  }
  follow(stick);
});

function sendMessage(text) {
  text = String(text || "").trim();
  if (!text || busy || waitingCard) { return; }
  log.appendChild(el("div", "bubble user", text));
  follow(true);
  setBusy(true);
  bridge.send(text).then((reply) => {
    if (reply && reply.ok === false) { page.refused(reply.reason); setBusy(false); }
  }, () => {});
}

sendButton.addEventListener("click", () => { const text = input.value; input.value = ""; sendMessage(text); });
input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    if (!busy && !waitingCard) { const text = input.value; input.value = ""; sendMessage(text); }
  }
});
