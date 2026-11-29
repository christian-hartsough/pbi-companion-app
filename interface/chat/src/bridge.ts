// Step 4: the page's side of the push bridge (decision log row 38), shared by both chat pages.
// Python pushes numbered batches of AG-UI events into receive() with run_js. This checks they arrive whole and in
// order, times them, remembers each proposed call and each pause for approval, and hands every event on.
export function createBridge() {
  const listeners = new Set();
  const stats = { received: 0, gaps: 0, duplicates: 0, batches: 0, largest_batch: 0, types: {}, errors: [] };
  const delivery = [];                // ms from the core making an event to the page having it
  const calls = new Map();            // tool call ID -> { name, args }, from the TOOL_CALL events
  const interrupts = new Map();       // interrupt ID -> the interrupt, from RUN_FINISHED
  let cursor = 0;

  function note(ev) {
    if (ev.type === "TOOL_CALL_START") { calls.set(ev.toolCallId, { name: ev.toolCallName, args: "" }); }
    else if (ev.type === "TOOL_CALL_ARGS" && calls.has(ev.toolCallId)) { calls.get(ev.toolCallId).args += ev.delta || ""; }
    else if (ev.type === "RUN_FINISHED" && ev.outcome && ev.outcome.type === "interrupt") {
      (ev.outcome.interrupts || []).forEach((it) => interrupts.set(it.id, it));
    }
  }

  function receive(batch) {
    const now = performance.timeOrigin + performance.now();
    stats.batches += 1;
    stats.largest_batch = Math.max(stats.largest_batch, (batch || []).length);
    (batch || []).forEach((item) => {
      if (item.seq <= cursor) { stats.duplicates += 1; return; }
      if (item.seq !== cursor + 1) { stats.gaps += item.seq - cursor - 1; }
      cursor = item.seq;
      stats.received += 1;
      const ev = item.event || {};
      stats.types[ev.type] = (stats.types[ev.type] || 0) + 1;
      if (typeof ev.timestamp === "number") { delivery.push(now - ev.timestamp); }
      note(ev);
      listeners.forEach((fn) => {
        try { fn(ev); } catch (error) { stats.errors.push(String(error).slice(0, 200)); }
      });
    });
  }

  return {
    receive, stats, delivery, calls, interrupts,
    subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn); },
    send(text) { return window.pywebview.api.send(text); },
    respond(interruptId, approved, digest, reason) {
      return window.pywebview.api.respond(interruptId, approved === true, digest || null, reason || null);
    }
  };
}
