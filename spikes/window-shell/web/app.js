// Step 1 test page logic: a classic script (no ES modules), so it also loads from file://.
// It tells Python when the page is ready, then pings Python every 100 ms to measure how quickly the
// JS-to-Python bridge answers, and watches animation frames for stalls. Python ends the test.
(function () {
  var pings = [];          // [phase, round-trip ms]
  var frameGaps = [];      // ms between animation frames
  var lastFrame = null;
  function onFrame(t) {
    if (lastFrame !== null) { frameGaps.push(t - lastFrame); }
    lastFrame = t;
    window.requestAnimationFrame(onFrame);
  }
  function summarize(values) {
    if (!values.length) { return { count: 0 }; }
    var sorted = values.slice().sort(function (a, b) { return a - b; });
    var pick = function (q) { return sorted[Math.min(sorted.length - 1, Math.floor(q * sorted.length))]; };
    return { count: values.length, median_ms: Math.round(pick(0.5) * 10) / 10,
             p95_ms: Math.round(pick(0.95) * 10) / 10, max_ms: Math.round(sorted[sorted.length - 1] * 10) / 10 };
  }
  window.collectStats = function () {  // Python calls this at the end of the test
    var byPhase = {};
    pings.forEach(function (p) { (byPhase[p[0]] = byPhase[p[0]] || []).push(p[1]); });
    var out = { frame_gaps: summarize(frameGaps), pings: {} };
    Object.keys(byPhase).forEach(function (k) { out.pings[k] = summarize(byPhase[k]); });
    return out;
  };
  window.addEventListener("pywebviewready", function () {
    document.getElementById("status").textContent = "Connected to Python. Measuring...";
    window.pywebview.api.ready({ dom_ms: Math.round(performance.now()) });
    window.requestAnimationFrame(onFrame);
    setInterval(function () {
      var started = performance.now();
      window.pywebview.api.ping().then(function (phase) { pings.push([phase, performance.now() - started]); });
    }, 100);
  });
})();
