// Step 3 test page: the Monaco DAX editor, with autocomplete fed from the live model through Python.
// A classic script, loaded after Monaco's bundle (dist/editor.js), meters.js and dax.js.
//
// Python pushes events into the page with run_js (decision log row 38): the model's names arrive as an AG-UI
// STATE_SNAPSHOT event. Python also sends the page its settings (configure) once the page reports ready.
//
// The automatic run, once both have arrived:
// 1. a second of idle measurements, then a deliberate freeze the meters must see (rule R-16);
// 2. autocomplete on the live model's names: tables, a table's columns, measures, functions and the model's own
//    functions, five times each. Each time: the time from asking for suggestions to the list on screen, and
//    whether the list offered every name the model has for that context;
// 3. the same on a made-up model with 12,000 columns, to see how it scales;
// 4. a typing burst: DAX typed at about 30 characters a second, with suggestions popping up, while frames are measured.
(function () {
  "use strict";
  var started = performance.now();
  var $ = function (id) { return document.getElementById(id); };
  var api = null, config = null, catalog = null, source = null, editor = null;
  var timings = { script_start_ms: Math.round(started) };
  var results = { live: [], scale: [] };
  var autoStarted = false;

  // ---- Monaco, with its worker made from text: a file:// page can't start a worker from a file -------------
  var workersMade = 0;
  window.MonacoEnvironment = {
    getWorker: function (moduleId, label) {
      workersMade += 1;
      var blob = new Blob([window.MONACO_EDITOR_WORKER_SOURCE || ""], { type: "text/javascript" });
      return new Worker(URL.createObjectURL(blob), { name: label });
    }
  };
  Dax.register(monaco);
  editor = monaco.editor.create($("editor"), {
    value: "// Type a DAX measure. Start with ' for tables, [ for measures, a table then [ for its columns,\n" +
           "// or letters for functions. The names come from your model.\n",
    language: "dax", theme: "dax-light", automaticLayout: true, minimap: { enabled: false }, fontSize: 14
  });
  timings.editor_created_ms = Math.round(performance.now());
  window.requestAnimationFrame(function () { timings.first_frame_ms = Math.round(performance.now()); });

  function setStatus(text) { $("status").textContent = text; }
  function summaryText() {
    if (!catalog) { return "Waiting for the model's names..."; }
    return catalog.tables.length + " tables, " + catalog.columns.length + " columns, " + catalog.measures.length +
      " measures, " + catalog.functions.length + " model functions";
  }

  // ---- What Python pushes in ------------------------------------------------------------------------------
  var seen = { received: 0, gaps: 0, duplicates: 0, errors: [] };
  var cursor = 0;
  function receive(batch) {
    (batch || []).forEach(function (item) {
      if (item.seq <= cursor) { seen.duplicates += 1; return; }
      if (item.seq !== cursor + 1) { seen.gaps += item.seq - cursor - 1; }
      cursor = item.seq;
      seen.received += 1;
      var ev = item.event || {};
      try {
        if (ev.type === "STATE_SNAPSHOT" && ev.snapshot && ev.snapshot.modelCatalog) {
          var before = catalog ? summaryText() : null;
          catalog = ev.snapshot.modelCatalog;
          source = ev.snapshot.source || null;
          Dax.setCatalog(catalog);
          if (!timings.catalog_ms) { timings.catalog_ms = Math.round(performance.now()); api.mark("catalog"); }
          $("catalog").textContent = summaryText();
          if (before !== null) {
            setStatus("Read the model again at " + new Date().toLocaleTimeString() + ". Before: " + before + ".");
          }
          maybeStartAuto();
        } else if (ev.type === "RUN_ERROR") {
          setStatus("Error: " + ev.message);
          seen.errors.push(String(ev.message).slice(0, 200));
        }
      } catch (error) {
        seen.errors.push(String(error).slice(0, 200));
      }
    });
  }

  // ---- The automatic run ----------------------------------------------------------------------------------
  function hideSuggest() { editor.trigger("test", "hideSuggestWidget", {}); }
  // The rows of a suggestion list that's on screen. Not ".suggest-widget.visible": Monaco adds that class 100 ms
  // after it shows the list (suggestWidget.js, 0.57.0), and no style depends on it, so it would time a timer.
  function suggestRows() {
    var widgets = document.querySelectorAll(".suggest-widget");
    for (var i = 0; i < widgets.length; i++) {
      if (widgets[i].offsetParent !== null && widgets[i].getBoundingClientRect().height > 0) {
        return widgets[i].querySelectorAll(".monaco-list-row").length;
      }
    }
    return 0;
  }

  function scenariosFor(names) {  // built from the names, so no model name is written into the test
    var list = [];
    if (names.tables.length) { list.push({ name: "tables", text: "Probe = '", kind: "table", expect: names.tables.length }); }
    // Every context runs, even when the names give it nothing to offer: then it fails instead of being skipped.
    // (B-05: the first Windows run skipped the column context, because no column came back with its table.)
    var best = null, counts = {};
    names.columns.forEach(function (c) { counts[c.table] = (counts[c.table] || 0) + 1; });
    names.measures.forEach(function (m) { counts[m.table] = (counts[m.table] || 0) + 1; });
    names.tables.forEach(function (t) { if (best === null || (counts[t] || 0) > (counts[best] || 0)) { best = t; } });
    if (best !== null) {
      list.push({ name: "a table's columns", text: "Probe = " + Dax.tableRef(best) + "[", kind: "column",
                  expect: counts[best] || 0 });
    }
    if (names.measures.length) { list.push({ name: "measures", text: "Probe = [", kind: "measure", expect: names.measures.length }); }
    list.push({ name: "functions", text: "Probe = SU", kind: "word", expect: null });
    if (names.functions.length) {
      list.push({ name: "model functions", text: "Probe = " + names.functions[0].slice(0, 3), kind: "word", expect: null });
    }
    return list;
  }

  function runScenario(scenario, record, done) {
    hideSuggest();
    editor.setValue(scenario.text);
    editor.setPosition({ lineNumber: 1, column: scenario.text.length + 1 });
    editor.focus();
    window.setTimeout(function () {
      var asked = performance.now();
      editor.trigger("test", "editor.action.triggerSuggest", {});
      (function wait() {
        var rows = suggestRows();
        if (rows || performance.now() - asked > 3000) {
          var last = Dax.lastResult() || {};
          record.push({ scenario: scenario.name, shown: rows > 0, ms: Meters.round(performance.now() - asked),
                        provider_ms: last.ms, kind_ok: last.kind === scenario.kind,
                        count_ok: scenario.expect === null ? last.count > 0 : last.count === scenario.expect });
          hideSuggest();
          window.setTimeout(done, 60);
        } else {
          window.requestAnimationFrame(wait);
        }
      }());
    }, 60);
  }

  function runAll(list, repeats, record, done) {
    var queue = [];
    for (var r = 0; r < repeats; r++) { list.forEach(function (s) { queue.push(s); }); }
    (function next() {
      if (!queue.length) { done(); return; }
      runScenario(queue.shift(), record, next);
    }());
  }

  function madeUpModel() {  // 300 tables x 40 columns, 600 measures: made-up names only
    var names = { tables: [], columns: [], measures: [], functions: catalog ? catalog.functions : [] };
    for (var t = 1; t <= 300; t++) {
      var table = "Contoso Table " + ("00" + t).slice(-3);
      names.tables.push(table);
      for (var c = 1; c <= 40; c++) { names.columns.push({ table: table, name: "Column " + c, type: "String" }); }
      names.measures.push({ table: table, name: "Measure " + t + " A" }, { table: table, name: "Measure " + t + " B" });
    }
    return names;
  }

  function typingBurst(done) {
    var t = catalog.tables[0] || "Sales";
    var cols = catalog.columns.filter(function (c) { return c.table === t; });
    var col = cols.length ? cols[0].name : "Amount";
    var line = "Probe = CALCULATE(SUM(" + Dax.tableRef(t) + "[" + col + "]), ALL(" + Dax.tableRef(t) + "))";
    var text = (line + "\n").repeat(4);
    editor.setValue("");
    editor.focus();
    Meters.setPhase("typing");
    var i = 0;
    var timer = window.setInterval(function () {
      if (i >= text.length) {
        window.clearInterval(timer);
        hideSuggest();
        Meters.setPhase("idle");
        done();
        return;
      }
      editor.trigger("keyboard", "type", { text: text.charAt(i) });
      i += 1;
    }, 33);
  }

  function maybeStartAuto() {
    if (!config || !config.auto || !catalog || autoStarted) { return; }
    autoStarted = true;
    setStatus("Automatic run: autocomplete on your model's names, then a 12,000-column made-up model, then typing.");
    window.setTimeout(function () {
      Meters.setPhase("control");
      window.setTimeout(function () {
        Meters.freeze(200);
        window.setTimeout(function () {
          Meters.setPhase("suggest");
          runAll(scenariosFor(catalog), 5, results.live, function () {
            var real = catalog;
            var made = madeUpModel();
            Dax.setCatalog(made);
            Meters.setPhase("suggest_scale");
            runAll(scenariosFor(made), 5, results.scale, function () {
              Dax.setCatalog(real);
              Meters.setPhase("idle");
              typingBurst(finish);
            });
          });
        }, 500);
      }, 100);
    }, 1000);
  }

  // ---- The hands-on run, and the end ----------------------------------------------------------------------
  function startHandsOn() {
    $("instructions").hidden = false;
    ["meter", "refresh", "finish"].forEach(function (id) { $(id).hidden = false; });
    $("meter").addEventListener("click", function () { Meters.freeze(300); });
    $("refresh").addEventListener("click", function () { setStatus("Reading the model again..."); api.refresh(); });
    $("finish").addEventListener("click", finish);
    Meters.setPhase("editing");
    setStatus("Ready. Type in the editor.");
    editor.focus();
  }

  function summarizeRuns(rows) {
    var out = {};
    rows.forEach(function (r) {
      var s = (out[r.scenario] = out[r.scenario] || { runs: 0, shown: 0, kind_ok: 0, count_ok: 0, ms: [], provider_ms: [] });
      s.runs += 1;
      s.shown += r.shown ? 1 : 0;
      s.kind_ok += r.kind_ok ? 1 : 0;
      s.count_ok += r.count_ok ? 1 : 0;
      s.ms.push(r.ms);
      if (typeof r.provider_ms === "number") { s.provider_ms.push(r.provider_ms); }
    });
    Object.keys(out).forEach(function (k) {
      out[k].ms = Meters.summarize(out[k].ms);
      out[k].provider_ms = Meters.summarize(out[k].provider_ms);
    });
    return out;
  }

  function collectStats() {
    var stats = Meters.collect();
    stats.config = config;
    stats.edge = (navigator.userAgent.match(/Edg\/([\d.]+)/) || [])[1] || null;
    stats.workers_made = workersMade;
    stats.timings = timings;
    stats.events = { received: seen.received, gaps: seen.gaps, duplicates: seen.duplicates, errors: seen.errors.slice(0, 5) };
    stats.catalog_counts = catalog ? { tables: catalog.tables.length, columns: catalog.columns.length,
                                       measures: catalog.measures.length, functions: catalog.functions.length } : null;
    stats.dax_functions = Dax.functionCount;
    stats.suggest = { live: summarizeRuns(results.live), scale: summarizeRuns(results.scale) };
    stats.styled = !!document.querySelector(".monaco-editor .view-lines");
    return stats;
  }

  function finish() {
    Meters.setPhase("done");
    setStatus("Finished. The window closes by itself.");
    $("finish").disabled = true;
    api.finish(collectStats());
  }

  function configure(settings) {  // called once by Python, with run_js, after the page reports ready
    if (config) { return; }
    config = { auto: settings.auto === true, page: settings.page === "strict" ? "strict" : "normal",
               source: settings.source === "real" ? "real" : "fake" };
    $("mode").textContent = (config.auto ? "Automatic" : "Hands-on") + " · " +
      (config.source === "real" ? "your model, through Microsoft's server" : "made-up model, offline") +
      (config.page === "strict" ? " · strict page policy" : "");
    if (config.auto) { maybeStartAuto(); } else { startHandsOn(); }
  }

  window.editorTest = { receive: receive, configure: configure, collectStats: collectStats };
  window.addEventListener("pywebviewready", function () {
    api = window.pywebview.api;
    timings.bridge_ready_ms = Math.round(performance.now());
    api.ready({ edge: (navigator.userAgent.match(/Edg\/([\d.]+)/) || [])[1] || null });
    Meters.setPhase("idle");
    Meters.startFrames();
    Meters.startPings(function () { return api.ping(); });
    setStatus("Connected. Waiting for Python...");
    $("catalog").textContent = summaryText();
  });
})();
