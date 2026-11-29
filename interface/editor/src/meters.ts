// Step 3 meters: the step 2 page's measurements as a reusable classic script (window.Meters), plus two additions.
// - Long frames name the script that ran longest in them (the Long Animation Frames API's script timing), so a
//   stall can be explained, not just counted.
// - The page policy control (rule R-16): the page tries eval() once. Under the strict page policy, that must be
//   blocked, which proves the policy is in force. On the normal page, it must work.
// Measurements are grouped by phase. A deliberate freeze's measurements always count as "control".
(function () {
  "use strict";
  var phase = "loading";
  var phaseLog = [[0, "loading"]];
  var controlWindows = [];
  var frames = [], pings = [], longFrames = [], slowInteractions = [], inputs = [];
  var pingsSent = 0, lastFrame = null;
  var violations = {};

  function setPhase(next) {
    if (next !== phase) { phase = next; phaseLog.push([performance.now(), next]); }
  }
  function phaseOf(start, length) {
    for (var i = 0; i < controlWindows.length; i++) {
      if (start <= controlWindows[i][1] && start + length >= controlWindows[i][0]) { return "control"; }
    }
    for (var j = phaseLog.length - 1; j >= 0; j--) {
      if (phaseLog[j][0] <= start) { return phaseLog[j][1]; }
    }
    return phaseLog[0][1];
  }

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
  function fileName(url) { return String(url || "").split(/[\/\\]/).pop().split("?")[0]; }
  function topScript(entry) {  // the script that ran longest in a long frame
    var best = null;
    (entry.scripts || []).forEach(function (s) { if (!best || s.duration > best.duration) { best = s; } });
    return best ? { invoker: String(best.invoker || "").slice(0, 80), source: fileName(best.sourceURL),
                    function: String(best.sourceFunctionName || "").slice(0, 60),
                    ms: Math.round(best.duration) } : null;
  }
  var longFrameApi = observe("long-animation-frame", {}, function (e) {
    longFrames.push([e.startTime, e.duration, topScript(e)]);
  }) ? "long-animation-frame" : (observe("longtask", {}, function (e) {
    longFrames.push([e.startTime, e.duration, null]);
  }) ? "longtask" : "none");
  var eventTimingApi = observe("event", { durationThreshold: 16 }, function (e) {
    if (e.interactionId) { slowInteractions.push([e.startTime, e.duration, e.name, e.interactionId]); }
  }) ? "event" : "none";
  ["keydown", "pointerdown", "wheel"].forEach(function (type) {
    window.addEventListener(type, function (e) {
      if (e.isTrusted) { inputs.push([e.timeStamp, performance.now() - e.timeStamp, type]); }
    }, { capture: true, passive: true });
  });
  document.addEventListener("securitypolicyviolation", function (e) {
    var key = e.effectiveDirective || e.violatedDirective;
    violations[key] = (violations[key] || 0) + 1;
  });
  var policy = (function () {  // the control: is eval blocked here?
    try { eval("1"); return { eval_blocked: false }; } catch (error) { return { eval_blocked: true }; }
  }());

  function round(x) { return Math.round(x * 10) / 10; }
  function summarize(values) {
    if (!values.length) { return { count: 0 }; }
    var sorted = values.slice().sort(function (a, b) { return a - b; });
    var pick = function (q) { return sorted[Math.min(sorted.length - 1, Math.floor(q * sorted.length))]; };
    return { count: values.length, median_ms: round(pick(0.5)), p95_ms: round(pick(0.95)),
             max_ms: round(sorted[sorted.length - 1]) };
  }
  function byPhase(rows, extra) {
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

  function freeze(ms) {  // block the page on purpose; the meters must see it
    var started = performance.now();
    while (performance.now() - started < ms) { /* deliberate */ }
    controlWindows.push([started, performance.now()]);
  }
  function startFrames() { window.requestAnimationFrame(onFrame); }
  function startPings(ping) {
    window.setInterval(function () {
      var sent = performance.now();
      pingsSent += 1;
      ping().then(function () { pings.push([sent, performance.now() - sent]); }, function () {});
    }, 100);
  }

  function collect() {
    var interactions = {};
    slowInteractions.forEach(function (row) {
      if (!interactions[row[3]] || interactions[row[3]][1] < row[1]) { interactions[row[3]] = row; }
    });
    var inputCounts = {};
    inputs.forEach(function (row) {
      var p = phaseOf(row[0], row[1]);
      inputCounts[p] = (inputCounts[p] || 0) + 1;
    });
    return {
      apis: { long_frames: longFrameApi, event_timing: eventTimingApi },
      policy: { eval_blocked: policy.eval_blocked, violations: violations },
      frames: byPhase(frames, slowShare),
      pings: byPhase(pings),
      pings_unanswered: Math.max(0, pingsSent - pings.length - 1),
      long_frames: byPhase(longFrames),
      long_frame_scripts: longFrames.filter(function (row) { return phaseOf(row[0], row[1]) !== "control"; })
        .slice(-20).map(function (row) { return { phase: phaseOf(row[0], row[1]), ms: Math.round(row[1]), script: row[2] }; }),
      inputs: { by_phase: inputCounts, wait_ms: byPhase(inputs) },
      slow_interactions: byPhase(Object.keys(interactions).map(function (k) { return interactions[k]; })),
      controls: controlWindows.map(function (w) { return round(w[1] - w[0]); })
    };
  }

  window.Meters = { setPhase: setPhase, phase: function () { return phase; }, freeze: freeze, collect: collect,
                    startFrames: startFrames, startPings: startPings, summarize: summarize, round: round };
})();
