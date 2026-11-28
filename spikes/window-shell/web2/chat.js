// Step 2 test page: a chat transcript fed by AG-UI events from the Python core, through pywebview's bridge.
// A classic script (no ES modules), so it loads from file://. Python ends each window once the page calls finish().
//
// Model text is untrusted: this page only ever sets it as text (textContent, appendData), never as HTML.
//
// What it measures, by phase (idle, control, waiting, streaming, card):
// - frame gaps: the time between animation frames, so stutter shows;
// - long frames: frames over 50 ms, from the Long Animation Frames API where WebView2 has it;
// - pings: the page asking Python something every 100 ms, so a busy bridge shows;
// - delivery: the time from the core making an event to the page having it (both clocks are the PC's own clock);
// - input: every real key press, click and wheel turn, and how long it waited for the page. Also every interaction
//   of 16 ms or more, from the Event Timing API;
// - approvals: a click on the card to the change's result arriving.
// The control (rule R-16): the page freezes itself on purpose, and the meters must see it. Otherwise a "smooth"
// result could just mean the meters were blind.
(function () {
  "use strict";

  // Python sends the settings with run_js once the page reports ready (configure, below). The page address has no
  // query string: pywebview passes it through .NET's Uri, which reads "?" in a file address as part of the name.
  var config = null;
  var AUTO_STALL_MS = 200;      // the automatic run's deliberate freeze
  var HANDS_ON_STALL_MS = 300;  // the Check the meter button's deliberate freeze
  var SCRIPT = [                // the automatic run: approve the first change, decline the second
    { send: "Add a measure for Contoso sales by region." },
    { answer: true },
    { send: "Add a measure for Contoso returns." },
    { answer: false, reason: "Declined by the automatic test." }
  ];

  var api = null;
  var $ = function (id) { return document.getElementById(id); };
  var log = $("log"), input = $("input"), sendButton = $("send");

  // ---- Phases and measurements -------------------------------------------------------------------------------
  var phase = "loading";
  var phaseLog = [[0, "loading"]];  // [time, phase], whenever the phase changes
  var controlWindows = [];          // [start, end] of each deliberate freeze
  function setPhase(next) {
    if (next !== phase) { phase = next; phaseLog.push([performance.now(), next]); }
  }
  function phaseOf(start, length) {  // a freeze's measurements belong to the control, whatever the phase
    for (var i = 0; i < controlWindows.length; i++) {
      if (start <= controlWindows[i][1] && start + length >= controlWindows[i][0]) { return "control"; }
    }
    for (var j = phaseLog.length - 1; j >= 0; j--) {
      if (phaseLog[j][0] <= start) { return phaseLog[j][1]; }
    }
    return phaseLog[0][1];
  }

  var frames = [];            // [start, ms]
  var pings = [];             // [start, ms]
  var pingsSent = 0;
  var longFrames = [];        // [start, ms]
  var slowInteractions = [];  // [start, ms, name, interactionId]
  var inputs = [];            // [start, ms until our handler ran, type]
  var delivery = [];          // [time received, ms]
  var seen = { received: 0, gaps: 0, duplicates: 0, batches: 0, largest_batch: 0, types: {}, errors: [] };
  var cursor = 0;             // the number of the last event received
  var approvals = [];         // {decision, ms}
  var refused = [];           // answers and messages the core turned away
  var cards = 0, textChars = 0, declineReasonSeen = false, marked = false;
  var busy = false, step = 0, pendingAnswer = null, lastReason = null;

  var lastFrame = null;
  function onFrame(t) {
    if (lastFrame !== null) { frames.push([lastFrame, t - lastFrame]); }
    lastFrame = t;
    window.requestAnimationFrame(onFrame);
  }

  function observe(type, options, onEntry) {
    try {
      if (!window.PerformanceObserver || PerformanceObserver.supportedEntryTypes.indexOf(type) < 0) { return false; }
      var settings = { type: type, buffered: true };
      Object.keys(options).forEach(function (key) { settings[key] = options[key]; });
      new PerformanceObserver(function (list) { list.getEntries().forEach(onEntry); }).observe(settings);
      return true;
    } catch (error) {
      return false;
    }
  }
  var longFrameApi = observe("long-animation-frame", {}, function (e) { longFrames.push([e.startTime, e.duration]); })
    ? "long-animation-frame"
    : (observe("longtask", {}, function (e) { longFrames.push([e.startTime, e.duration]); }) ? "longtask" : "none");
  var eventTimingApi = observe("event", { durationThreshold: 16 }, function (e) {
    if (e.interactionId) { slowInteractions.push([e.startTime, e.duration, e.name, e.interactionId]); }
  }) ? "event" : "none";
  ["keydown", "pointerdown", "wheel"].forEach(function (type) {
    window.addEventListener(type, function (e) {
      if (e.isTrusted) { inputs.push([e.timeStamp, performance.now() - e.timeStamp, type]); }
    }, { capture: true, passive: true });
  });

  function round(x) { return Math.round(x * 10) / 10; }
  function summarize(values) {
    if (!values.length) { return { count: 0 }; }
    var sorted = values.slice().sort(function (a, b) { return a - b; });
    var pick = function (q) { return sorted[Math.min(sorted.length - 1, Math.floor(q * sorted.length))]; };
    return { count: values.length, median_ms: round(pick(0.5)), p95_ms: round(pick(0.95)),
             max_ms: round(sorted[sorted.length - 1]) };
  }
  function byPhase(rows, extra) {  // rows are [start, ms, ...]
    var groups = {};
    rows.forEach(function (row) {
      var p = phaseOf(row[0], row[1]);
      (groups[p] = groups[p] || []).push(row[1]);
    });
    var out = {};
    Object.keys(groups).forEach(function (p) {
      out[p] = summarize(groups[p]);
      if (extra) { extra(out[p], groups[p]); }
    });
    return out;
  }
  function slowShare(summary, values) {
    var slow = values.filter(function (v) { return v > 50; }).length;
    summary.over_50_ms = slow;
    summary.over_50_share = Math.round((slow / values.length) * 10000) / 10000;
  }
  function phaseSeconds() {
    var out = {}, now = performance.now();
    phaseLog.forEach(function (entry, i) {
      var end = i + 1 < phaseLog.length ? phaseLog[i + 1][0] : now;
      out[entry[1]] = Math.round(((out[entry[1]] || 0) + (end - entry[0]) / 1000) * 100) / 100;
    });
    return out;
  }
  function edgeVersion() {
    var match = navigator.userAgent.match(/Edg\/([\d.]+)/);
    return match ? match[1] : null;
  }

  function collectStats() {
    var interactions = {};  // the slowest entry of each interaction (a click is pointerdown, pointerup and click)
    slowInteractions.forEach(function (row) {
      var key = row[3];
      if (!interactions[key] || interactions[key][1] < row[1]) { interactions[key] = row; }
    });
    var interactionRows = Object.keys(interactions).map(function (k) { return interactions[k]; });
    var deliveryMs = delivery.map(function (row) { return row[1]; });
    var inputCounts = {};
    inputs.forEach(function (row) {
      var p = phaseOf(row[0], row[1]);
      inputCounts[p] = (inputCounts[p] || 0) + 1;
    });
    return {
      config: config,
      edge: edgeVersion(),
      apis: { long_frames: longFrameApi, event_timing: eventTimingApi },
      events: { received: seen.received, last_number: cursor, gaps: seen.gaps, duplicates: seen.duplicates,
                batches: seen.batches, largest_batch: seen.largest_batch, types: seen.types,
                errors: seen.errors.slice(0, 5) },
      delivery_ms: Object.assign(summarize(deliveryMs),
                                 { min_ms: deliveryMs.length ? round(Math.min.apply(null, deliveryMs)) : null }),
      frames: byPhase(frames, slowShare),
      pings: byPhase(pings),
      pings_unanswered: Math.max(0, pingsSent - pings.length - 1),  // one may still be on its way
      long_frames: byPhase(longFrames),
      inputs: { by_phase: inputCounts, wait_ms: byPhase(inputs) },
      slow_interactions: byPhase(interactionRows),
      controls: controlWindows.map(function (w) { return round(w[1] - w[0]); }),
      cards: cards,
      approvals: approvals,
      refused: refused,
      text_chars: textChars,
      decline_reason_seen: declineReasonSeen,
      phases_s: phaseSeconds()
    };
  }

  // ---- Rendering ---------------------------------------------------------------------------------------------
  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) { node.className = className; }
    if (text !== undefined && text !== null) { node.textContent = text; }
    return node;
  }
  function setStatus(text) { $("status").textContent = text; }
  function nearBottom() { return log.scrollHeight - log.scrollTop - log.clientHeight < 48; }
  function note(text) { log.appendChild(el("div", "note", text)); }
  function setBusy(value) {
    busy = value;
    sendButton.disabled = busy || pendingCard();
  }
  function pendingCard() { return phase === "card"; }

  var texts = {};  // message ID -> its text node
  var calls = {};  // tool call ID -> {name, args, parsed, pre}
  function startText(id) {
    var bubble = el("div", "bubble assistant");
    texts[id] = document.createTextNode("");
    bubble.appendChild(texts[id]);
    log.appendChild(bubble);
  }
  function addText(id, delta) {
    if (!texts[id]) { startText(id); }
    texts[id].appendData(delta);
    textChars += delta.length;
  }
  function startCall(id, name) {
    var box = el("div", "call");
    box.appendChild(el("div", "call-title", "Proposed change: " + name));
    var pre = el("pre", "call-args");
    box.appendChild(pre);
    log.appendChild(box);
    calls[id] = { name: name, args: "", parsed: null, pre: pre };
  }
  function endCall(id) {
    var call = calls[id];
    if (!call) { return; }
    try { call.parsed = JSON.parse(call.args); } catch (error) { call.parsed = null; }
    call.pre.textContent = call.parsed ? JSON.stringify(call.parsed, null, 2) : call.args;
  }
  function describe(call) {
    var a = call.parsed || {};
    var what = (a.operation || "change") + " measure " + (a.name ? "\u201c" + a.name + "\u201d" : "");
    return what.charAt(0).toUpperCase() + what.slice(1) + (a.table ? " in table " + a.table : "") + ".";
  }

  function showCard(interrupt) {
    cards += 1;
    setPhase("card");
    setBusy(false);
    var call = calls[interrupt.toolCallId] || { name: "?", args: "", parsed: null };
    var digest = (interrupt.metadata || {}).args_digest || "";
    var card = el("section", "card");
    card.appendChild(el("h3", null, "Approve this change?"));
    card.appendChild(el("p", null, describe(call)));
    card.appendChild(el("pre", "call-args", call.parsed ? JSON.stringify(call.parsed, null, 2) : call.args));
    card.appendChild(el("p", "fingerprint", "Fingerprint of this exact change: " + digest.slice(0, 16)));
    var reason = el("input", "reason");
    reason.type = "text";
    reason.placeholder = "Reason, if you decline (optional)";
    card.appendChild(reason);
    var row = el("div", "buttons");
    var approve = el("button", "approve", "Approve");
    var decline = el("button", "decline", "Decline");
    row.appendChild(approve);
    row.appendChild(decline);
    card.appendChild(row);
    var outcome = el("p", "outcome", "");
    card.appendChild(outcome);
    log.appendChild(card);
    log.scrollTop = log.scrollHeight;

    function answer(approved) {
      approve.disabled = decline.disabled = true;  // one answer per card; the core refuses a second one anyway
      setPhase("waiting");
      lastReason = approved ? null : (reason.value.trim() || "Declined in the window.");
      pendingAnswer = { toolCallId: interrupt.toolCallId, decision: approved ? "approve" : "decline",
                        at: performance.now(), line: outcome };
      api.respond(interrupt.id, approved, digest, lastReason).then(function (reply) {
        if (reply && !reply.ok) {
          refused.push(reply.reason);
          outcome.textContent = "Not accepted: " + reply.reason;
          approve.disabled = decline.disabled = false;
          pendingAnswer = null;
          setPhase("card");
        }
      }, function () {});
    }
    approve.addEventListener("click", function () { answer(true); });
    decline.addEventListener("click", function () { answer(false); });

    var next = SCRIPT[step];
    if (config.auto && next && "answer" in next) {
      step += 1;
      if (!next.answer) { reason.value = next.reason; }
      window.setTimeout(function () { (next.answer ? approve : decline).click(); }, 600);
    }
  }

  function showResult(ev) {
    var text = typeof ev.content === "string" ? ev.content : JSON.stringify(ev.content);
    if (pendingAnswer && pendingAnswer.toolCallId === ev.toolCallId) {
      approvals.push({ decision: pendingAnswer.decision, ms: round(performance.now() - pendingAnswer.at) });
      pendingAnswer.line.textContent = (pendingAnswer.decision === "approve" ? "Applied: " : "Declined: ") + text;
      if (pendingAnswer.decision === "decline" && lastReason && text.indexOf(lastReason) >= 0) {
        declineReasonSeen = true;  // the model was told why
      }
      pendingAnswer = null;
    } else {
      note("Result: " + text);
    }
  }

  function finishRun(ev) {
    var outcome = ev.outcome || {};
    if (outcome.type === "interrupt" && outcome.interrupts && outcome.interrupts.length) {
      showCard(outcome.interrupts[0]);
      return;
    }
    setPhase("idle");
    setBusy(false);
    setStatus("Ready.");
    if (config.auto) { window.setTimeout(next, 1000); }
  }

  function apply(ev) {
    switch (ev.type) {
      case "RUN_STARTED": setPhase("streaming"); setStatus("Working..."); break;
      case "TEXT_MESSAGE_START": startText(ev.messageId); break;
      case "TEXT_MESSAGE_CONTENT":
        addText(ev.messageId, ev.delta || "");
        if (!marked) { marked = true; api.mark("streaming"); }
        break;
      case "TOOL_CALL_START": startCall(ev.toolCallId, ev.toolCallName); break;
      case "TOOL_CALL_ARGS": if (calls[ev.toolCallId]) { calls[ev.toolCallId].args += ev.delta || ""; } break;
      case "TOOL_CALL_END": endCall(ev.toolCallId); break;
      case "TOOL_CALL_RESULT": showResult(ev); break;
      case "RUN_FINISHED": finishRun(ev); break;
      case "RUN_ERROR": note("Error: " + ev.message); setPhase("idle"); setBusy(false); break;
      default: break;
    }
  }

  // Both bridges end here: Python's push calls it with run_js, and the pull loop calls it with each answer.
  function receive(batch) {
    if (!batch || !batch.length) { return; }
    var stick = nearBottom();  // keep following the reply, unless you scrolled up to read
    var now = performance.timeOrigin + performance.now();
    seen.batches += 1;
    seen.largest_batch = Math.max(seen.largest_batch, batch.length);
    for (var i = 0; i < batch.length; i++) {
      var item = batch[i];
      if (item.seq <= cursor) { seen.duplicates += 1; continue; }
      if (item.seq !== cursor + 1) { seen.gaps += item.seq - cursor - 1; }
      cursor = item.seq;
      seen.received += 1;
      var ev = item.event || {};
      seen.types[ev.type] = (seen.types[ev.type] || 0) + 1;
      if (typeof ev.timestamp === "number") { delivery.push([performance.now(), now - ev.timestamp]); }
      try {
        apply(ev);
      } catch (error) {
        seen.errors.push(String(error).slice(0, 200));
      }
    }
    if (stick) { log.scrollTop = log.scrollHeight; }
  }

  function pull() {
    api.poll(cursor).then(function (batch) {
      receive(batch);
      pull();
    }, function (error) {
      seen.errors.push("poll: " + String(error).slice(0, 120));
      window.setTimeout(pull, 250);
    });
  }

  function startPings() {
    window.setInterval(function () {
      var sent = performance.now();
      pingsSent += 1;
      api.ping().then(function () { pings.push([sent, performance.now() - sent]); }, function () {});
    }, 100);
  }

  // ---- Sending, the automatic run, and the hands-on run ---------------------------------------------------
  function sendMessage(text) {
    text = String(text || "").trim();
    if (!text || busy || pendingCard()) { return; }
    var bubble = el("div", "bubble user", text);
    log.appendChild(bubble);
    log.scrollTop = log.scrollHeight;
    setPhase("waiting");
    setBusy(true);
    api.send(text).then(function (reply) {
      if (reply && !reply.ok) {
        refused.push(reply.reason);
        note("Not sent: " + reply.reason);
        setPhase("idle");
        setBusy(false);
      }
    }, function () {});
  }

  function freeze(ms) {  // the deliberate freeze the meters must see
    var started = performance.now();
    while (performance.now() - started < ms) { /* block the page on purpose */ }
    controlWindows.push([started, performance.now()]);
  }

  function next() {  // the automatic run's next message, or the end
    var item = SCRIPT[step];
    if (!item) { finish(); return; }
    if (item.send) {
      step += 1;
      sendMessage(item.send);
    }
  }

  function finish() {
    setPhase("done");
    setStatus("Finished. The window closes by itself.");
    sendButton.disabled = true;
    $("finish").disabled = true;
    api.finish(collectStats());
  }

  function startAuto() {
    setStatus("Automatic run: approve the first change, decline the second.");
    window.setTimeout(function () {  // after a second of idle measurements, the control
      setPhase("control");
      window.setTimeout(function () {
        freeze(AUTO_STALL_MS);
        window.setTimeout(function () { setPhase("idle"); next(); }, 500);
      }, 100);
    }, 1000);
  }

  function startHandsOn() {
    $("instructions").hidden = false;
    $("meter").hidden = false;
    $("finish").hidden = false;
    setStatus("Ready.");
    $("meter").addEventListener("click", function () { freeze(HANDS_ON_STALL_MS); });
    $("finish").addEventListener("click", finish);
    sendButton.addEventListener("click", function () {
      var text = input.value;
      input.value = "";
      sendMessage(text);
    });
    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        if (!busy && !pendingCard()) {
          var text = input.value;
          input.value = "";
          sendMessage(text);
        }
      }
    });
  }

  function configure(settings) {  // called once by Python, with run_js, after the page reports ready
    if (config) { return; }
    config = { bridge: settings.bridge === "pull" ? "pull" : "push", auto: settings.auto === true,
               page: settings.page === "strict" ? "strict" : "normal" };
    $("mode").textContent = (config.auto ? "Automatic" : "Hands-on") + " \u00b7 " + config.bridge + " bridge" +
      (config.page === "strict" ? " \u00b7 strict page policy" : "");
    if (config.bridge === "pull") { pull(); }
    if (config.auto) { startAuto(); } else { startHandsOn(); }
  }

  window.chatTest = { receive: receive, collectStats: collectStats, configure: configure };
  window.addEventListener("pywebviewready", function () {
    api = window.pywebview.api;
    api.ready({ dom_ms: Math.round(performance.now()), edge: edgeVersion(),
                apis: { long_frames: longFrameApi, event_timing: eventTimingApi } });
    setPhase("idle");
    window.requestAnimationFrame(onFrame);
    startPings();
    setStatus("Connected. Waiting for Python...");
  });
})();
