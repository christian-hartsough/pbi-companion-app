// Step 4: what both chat pages share: the settings from Python, the meters, the automatic run, the hands-on run
// and the numbers sent back at the end. Each page supplies `ui`:
// - sendMessage(text): send a message the way a person would on that page;
// - thread(): the element that holds the conversation, to check what was drawn;
// - newestCard(): the newest approval card element. Its buttons carry data-approve and data-decline.
// Meters comes from meters.js (step 3's meters, loaded before the page's bundle).
export function startPage(bridge, ui) {
  const Meters = window.Meters;
  const $ = (id) => document.getElementById(id);
  const SCRIPT = [
    { send: "Add a measure for Contoso sales by region." },
    { answer: true },
    { send: "Add a measure for Contoso returns." },
    { answer: false, reason: "Declined by the automatic test." }
  ];
  let api = null, config = null, step = 0, markedStreaming = false;
  let cards = 0, declineReasonSeen = false, pending = null;
  const approvals = [], refused = [], timings = { script_start_ms: Math.round(performance.now()) };
  const page = { autoReason: null };

  // The control for the hostile-line check (rule R-16): one inline handler put straight into the page, with no
  // sanitizer. On the normal page it must run, which proves a hostile line would run too if a renderer let it
  // through. On the strict page the policy blocks it.
  (function control() {
    const probe = document.createElement("div");
    probe.hidden = true;
    probe.innerHTML = '<img src="data:image/png;base64,AAAA" onerror="window.__controlRan=(window.__controlRan||0)+1">';
    document.body.appendChild(probe);
    window.setTimeout(() => probe.remove(), 2000);
  }());

  bridge.subscribe((ev) => {
    if (ev.type === "RUN_STARTED") {
      Meters.setPhase("streaming");
    } else if (ev.type === "TEXT_MESSAGE_CONTENT" && !markedStreaming) {
      markedStreaming = true;
      api.mark("streaming");
    } else if (ev.type === "TOOL_CALL_RESULT" && pending && pending.toolCallId === ev.toolCallId) {
      approvals.push({ decision: pending.decision, ms: Meters.round(performance.now() - pending.at) });
      if (pending.decision === "decline" && pending.reason && String(ev.content).indexOf(pending.reason) >= 0) {
        declineReasonSeen = true;  // the model was told why
      }
      pending = null;
    } else if (ev.type === "RUN_FINISHED") {
      const outcome = ev.outcome || {};
      if (outcome.type === "interrupt") {
        cards += 1;
        Meters.setPhase("card");
        if (config && config.auto) { window.setTimeout(autoAnswer, 600); }
      } else {
        Meters.setPhase("idle");
        if (config && config.auto) { window.setTimeout(next, 1000); }
      }
    } else if (ev.type === "RUN_ERROR") {
      Meters.setPhase("idle");
      refused.push(String(ev.message || "").slice(0, 200));
    }
  });

  // The page calls this when a card is answered, by you or by the automatic run.
  page.answered = function (toolCallId, approved, reason) {
    Meters.setPhase("waiting");
    pending = { toolCallId: toolCallId, decision: approved ? "approve" : "decline", reason: reason, at: performance.now() };
  };
  page.refused = function (reason) { refused.push(String(reason).slice(0, 200)); };

  function next() {
    const item = SCRIPT[step];
    if (!item) { finish(); return; }
    if (item.send) { step += 1; ui.sendMessage(item.send); }
  }
  function autoAnswer() {
    const item = SCRIPT[step];
    if (!item || !("answer" in item)) { return; }
    step += 1;
    page.autoReason = item.answer ? null : item.reason;
    const card = ui.newestCard();
    const button = card && card.querySelector(item.answer ? "[data-approve]" : "[data-decline]");
    if (button) { button.click(); } else { refused.push("no card to answer"); finish(); }
  }

  function rendered() {  // was the markdown drawn as markdown?
    const thread = ui.thread();
    if (!thread) { return null; }
    const text = thread.innerText || "";
    return { code_blocks: thread.querySelectorAll("pre code").length, list_items: thread.querySelectorAll("li").length,
             headings: thread.querySelectorAll("h1, h2, h3").length, scripts: thread.querySelectorAll("script").length,
             handlers: thread.querySelectorAll("[onerror], [onload], [onclick]").length,
             hostile_ran: window.__pwned || 0,  // the stand-in's hostile line must never run
             control_ran: window.__controlRan || 0,  // and an unsanitized handler must, on the normal page
             // The hostile line arrived and was shown as text: its handler and its script tag, once per reply.
             hostile_shown_as_text: Math.min((text.match(/onerror=/g) || []).length, (text.match(/<script>/g) || []).length),
             text_chars: text.length };
  }

  function summarize(values) { return Meters.summarize(values); }
  function collectStats() {
    const stats = Meters.collect();
    stats.config = config;
    stats.ui = ui.name;
    stats.edge = (navigator.userAgent.match(/Edg\/([\d.]+)/) || [])[1] || null;
    stats.timings = timings;
    stats.events = Object.assign({}, bridge.stats, { types: bridge.stats.types, errors: bridge.stats.errors.slice(0, 5) });
    stats.delivery_ms = summarize(bridge.delivery);
    stats.cards = cards;
    stats.approvals = approvals;
    stats.refused = refused;
    stats.decline_reason_seen = declineReasonSeen;
    stats.rendered = rendered();
    return stats;
  }

  function finish() {
    Meters.setPhase("done");
    $("status").textContent = "Finished. The window closes by itself.";
    api.finish(collectStats());
  }

  function startAuto() {
    $("status").textContent = "Automatic run: approve the first change, decline the second.";
    window.setTimeout(() => {
      Meters.setPhase("control");
      window.setTimeout(() => {
        Meters.freeze(200);
        window.setTimeout(() => { Meters.setPhase("idle"); next(); }, 500);
      }, 100);
    }, 1000);
  }

  function startHandsOn() {
    $("instructions").hidden = false;
    $("meter").hidden = false;
    $("finish").hidden = false;
    $("meter").addEventListener("click", () => Meters.freeze(300));
    $("finish").addEventListener("click", finish);
    $("status").textContent = "Ready.";
  }

  page.configure = function (settings) {  // called once by Python, with run_js, after the page reports ready
    if (config) { return; }
    config = { auto: settings.auto === true, page: settings.page === "strict" ? "strict" : "normal", ui: ui.name };
    $("mode").textContent = (config.auto ? "Automatic" : "Hands-on") + " \u00b7 " + ui.name +
      (config.page === "strict" ? " \u00b7 strict page policy" : "");
    if (config.auto) { startAuto(); } else { startHandsOn(); }
  };
  page.collectStats = collectStats;

  window.chatBridge = { receive: bridge.receive };
  window.chatPage = page;
  window.addEventListener("pywebviewready", () => {
    api = window.pywebview.api;
    timings.bridge_ready_ms = Math.round(performance.now());
    api.ready({ edge: (navigator.userAgent.match(/Edg\/([\d.]+)/) || [])[1] || null, ui: ui.name });
    Meters.setPhase("idle");
    Meters.startFrames();
    Meters.startPings(() => api.ping());
    $("status").textContent = "Connected. Waiting for Python...";
  });
  return page;
}
