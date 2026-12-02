/**
 * Race tests for History ledger load generation + debounced persist key capture.
 * Run: `node --test interface/workbench/tests/history-ledger-races.mjs` (from repo or interface/).
 */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import test from "node:test";

const here = dirname(fileURLToPath(import.meta.url));
const ledgerSrc = join(here, "../src/history-ledger.ts");
const require = createRequire(import.meta.url);
const esbuild = require("esbuild");

function makeLocalStorage() {
  const map = new Map();
  return {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(k, String(v)),
    removeItem: (k) => map.delete(k),
    clear: () => map.clear(),
  };
}

async function loadLedgerModule() {
  const outDir = mkdtempSync(join(tmpdir(), "hist-ledger-"));
  const outfile = join(outDir, "history-ledger.mjs");
  const localStorage = makeLocalStorage();
  globalThis.__TEST_LOCAL_STORAGE__ = localStorage;
  await esbuild.build({
    entryPoints: [ledgerSrc],
    outfile,
    bundle: true,
    format: "esm",
    platform: "neutral",
    banner: {
      js:
        "const __ls = globalThis.__TEST_LOCAL_STORAGE__;" +
        "globalThis.window = globalThis;" +
        "globalThis.localStorage = __ls;" +
        "globalThis.window.localStorage = __ls;",
    },
  });
  const mod = await import(pathToFileURL(outfile).href + "?t=" + Date.now() + Math.random());
  return { mod, localStorage };
}

function sampleChange(id, title) {
  return {
    id,
    objectKey: "measure:" + id,
    title,
    description: "Updated calculation logic",
    kind: "measure",
    source: "manual",
    sourceLabel: "Manual",
    status: "modified",
    version: 1,
    at: "2026-12-02T10:00:00-05:00",
    author: "You",
    changes: { diff: "+ x", properties: [] },
    impact: { dependsOn: [], affected: [] },
    validation: { tests: "—", standards: "—" },
    detailsExtra: {},
  };
}

test("stale loadHistoryForFile does not overwrite after a newer file switch", async () => {
  const { mod } = await loadLedgerModule();
  mod.resetHistoryLedgerForTests();

  let releaseA;
  const gateA = new Promise((resolve) => {
    releaseA = resolve;
  });

  mod.setHistoryPersistBridge({
    load: async (fileKey) => {
      if (fileKey === "file-a") {
        await gateA;
        return [sampleChange("a1", "From A")];
      }
      return [sampleChange("b1", "From B")];
    },
    save: async () => true,
  });

  const pA = mod.loadHistoryForFile("file-a");
  const pB = mod.loadHistoryForFile("file-b");
  releaseA();
  const [resultA, resultB] = await Promise.all([pA, pB]);

  assert.equal(resultA, "stale");
  assert.equal(resultB, "disk");
  assert.equal(mod.getActiveHistoryFileKey(), "file-b");
  assert.equal(mod.isShowingHistorySeed(), false);
  assert.equal(mod.getLedgerChanges()[0]?.title, "From B");
  assert.equal(mod.getLedgerChanges()[0]?.id, "b1");
});

test("stale load completion does not cancel the active file pending persist", async () => {
  const { mod } = await loadLedgerModule();
  mod.resetHistoryLedgerForTests();

  const saves = [];
  let releaseA;
  const gateA = new Promise((resolve) => {
    releaseA = resolve;
  });

  mod.setHistoryPersistBridge({
    load: async (fileKey) => {
      if (fileKey === "file-a") {
        await gateA;
        return [sampleChange("a1", "From A")];
      }
      return [sampleChange("b1", "From B")];
    },
    save: async (fileKey, changes) => {
      saves.push({ fileKey, ids: changes.map((c) => c.id) });
      return true;
    },
  });

  const pA = mod.loadHistoryForFile("file-a");
  // Newer load finishes first while A is still gated.
  assert.equal(await mod.loadHistoryForFile("file-b"), "disk");
  assert.equal(mod.getLedgerChanges()[0]?.id, "b1");

  const live = mod.recordHistoryChange({
    objectKey: "measure:live",
    title: "Live After B",
    description: "Must survive stale A's cancel",
    kind: "measure",
    source: "manual",
  });
  assert.ok(live.id);

  // Stale A must not clear the debounced save for B.
  releaseA();
  assert.equal(await pA, "stale");

  assert.equal(await mod.flushPendingPersist(), true);
  assert.ok(
    saves.some((s) => s.fileKey === "file-b" && s.ids.includes(live.id)),
    "active file debounced history_save must still flush after a stale load returns",
  );
});

test("file switch flushes debounced persist to the original file key", async () => {
  const { mod } = await loadLedgerModule();
  mod.resetHistoryLedgerForTests();

  const saves = [];
  mod.setHistoryPersistBridge({
    load: async () => [],
    save: async (fileKey, changes) => {
      saves.push({ fileKey, ids: changes.map((c) => c.id) });
      return true;
    },
  });

  assert.equal(await mod.loadHistoryForFile("file-a"), "seed");
  const recorded = mod.recordHistoryChange({
    objectKey: "measure:sales",
    title: "Sales Amount",
    description: "Updated calculation logic",
    kind: "measure",
    source: "manual",
  });
  assert.equal(mod.getActiveHistoryFileKey(), "file-a");

  // Switch before the 120ms debounce fires — must flush to file-a, not file-b.
  assert.equal(await mod.loadHistoryForFile("file-b"), "seed");
  assert.equal(mod.getActiveHistoryFileKey(), "file-b");

  assert.ok(saves.length >= 1, "expected a flushed save");
  assert.equal(saves[0].fileKey, "file-a");
  assert.deepEqual(saves[0].ids, [recorded.id]);
  assert.equal(
    saves.filter((s) => s.fileKey === "file-b").length,
    0,
    "debounced write must not land on the new file key",
  );
});

test("pending persist keeps captured key when flushed after another record", async () => {
  const { mod } = await loadLedgerModule();
  mod.resetHistoryLedgerForTests();

  const saves = [];
  mod.setHistoryPersistBridge({
    load: async () => [],
    save: async (fileKey, changes) => {
      saves.push({ fileKey, count: changes.length, ids: changes.map((c) => c.id) });
      return true;
    },
  });

  await mod.loadHistoryForFile("file-a");
  const first = mod.recordHistoryChange({
    objectKey: "measure:x",
    title: "X",
    description: "Updated",
    kind: "measure",
    source: "manual",
  });
  const second = mod.recordHistoryChange({
    objectKey: "measure:y",
    title: "Y",
    description: "Updated",
    kind: "measure",
    source: "manual",
  });
  const ok = await mod.flushPendingPersist();
  assert.equal(ok, true);
  assert.equal(saves.length, 1);
  assert.equal(saves[0].fileKey, "file-a");
  assert.equal(saves[0].count, 2);
  assert.deepEqual(saves[0].ids, [second.id, first.id]);
});

test("mid-load record cannot persist prior file rows under the new key", async () => {
  const { mod } = await loadLedgerModule();
  mod.resetHistoryLedgerForTests();

  const saves = [];
  let releaseB;
  const gateB = new Promise((resolve) => {
    releaseB = resolve;
  });

  mod.setHistoryPersistBridge({
    load: async (fileKey) => {
      if (fileKey === "file-a") return [sampleChange("a1", "From A")];
      await gateB;
      return [sampleChange("b1", "From B")];
    },
    save: async (fileKey, changes) => {
      saves.push({ fileKey, ids: changes.map((c) => c.id) });
      return true;
    },
  });

  assert.equal(await mod.loadHistoryForFile("file-a"), "disk");
  assert.equal(mod.getLedgerChanges()[0]?.id, "a1");

  const loadB = mod.loadHistoryForFile("file-b");
  // Wait until load flips the key (after flushing prior persist) and clears rows.
  for (let i = 0; i < 20 && mod.getActiveHistoryFileKey() !== "file-b"; i += 1) {
    await Promise.resolve();
  }
  // While bridge for B is in flight, activeFileKey is already B but prior rows
  // must already be cleared — a mid-load record must not re-attach a1.
  // Contoso seed must not flash: empty/loading until the bridge returns.
  assert.equal(mod.getActiveHistoryFileKey(), "file-b");
  assert.equal(mod.isHistoryLedgerLoading(), true);
  assert.equal(mod.isShowingHistorySeed(), false);
  assert.equal(mod.getLedgerChanges().length, 0);
  assert.equal(mod.getLedgerChanges().some((c) => c.id === "a1"), false);

  const mid = mod.recordHistoryChange({
    objectKey: "measure:mid",
    title: "Mid Load",
    description: "Recorded during await",
    kind: "measure",
    source: "manual",
  });
  assert.ok(mid.id);
  // Mid-load record must not clear loadingHistory (that would open the debounce window).
  assert.equal(mod.isHistoryLedgerLoading(), true);
  assert.equal(mod.getLedgerChanges().length, 0);

  releaseB();
  assert.equal(await loadB, "disk");
  assert.equal(mod.isHistoryLedgerLoading(), false);
  assert.equal(mod.getLedgerChanges()[0]?.id, "b1");
  assert.equal(mod.getLedgerChanges().some((c) => c.id === "a1"), false);
  assert.equal(mod.getLedgerChanges().some((c) => c.id === mid.id), false);

  // Finishing load cancels mid-await pending snapshots.
  assert.equal(await mod.flushPendingPersist(), false);
  assert.equal(
    saves.filter((s) => s.fileKey === "file-b" && s.ids.includes("a1")).length,
    0,
    "old file-a rows must never be saved under file-b",
  );
  assert.equal(
    saves.filter((s) => s.fileKey === "file-b" && s.ids.includes(mid.id)).length,
    0,
    "mid-load pending persist must be cleared when load finishes",
  );
});

test("mid-load debounce cannot write disk before in-flight load finishes", async () => {
  const { mod } = await loadLedgerModule();
  mod.resetHistoryLedgerForTests();

  const saves = [];
  let releaseB;
  const gateB = new Promise((resolve) => {
    releaseB = resolve;
  });

  mod.setHistoryPersistBridge({
    load: async (fileKey) => {
      if (fileKey === "file-a") return [sampleChange("a1", "From A")];
      await gateB;
      return [sampleChange("b1", "From B")];
    },
    save: async (fileKey, changes) => {
      saves.push({ fileKey, ids: changes.map((c) => c.id) });
      return true;
    },
  });

  assert.equal(await mod.loadHistoryForFile("file-a"), "disk");
  const loadB = mod.loadHistoryForFile("file-b");
  for (let i = 0; i < 20 && !mod.isHistoryLedgerLoading(); i += 1) {
    await Promise.resolve();
  }
  assert.equal(mod.isHistoryLedgerLoading(), true);

  const mid = mod.recordHistoryChange({
    objectKey: "measure:mid",
    title: "Mid Load",
    description: "Would clobber disk if debounce wrote",
    kind: "measure",
    source: "manual",
  });
  assert.ok(mid.id);

  // Debounce is 120ms — wait past it while load is still gated.
  await new Promise((resolve) => setTimeout(resolve, 200));
  assert.equal(mod.isHistoryLedgerLoading(), true);
  assert.equal(
    saves.filter((s) => s.fileKey === "file-b").length,
    0,
    "history_save must not fire for the new key while load is in flight",
  );
  assert.equal(await mod.flushPendingPersist(), false);
  assert.equal(await mod.persistHistoryLedger(), false);

  releaseB();
  assert.equal(await loadB, "disk");
  assert.equal(mod.getLedgerChanges()[0]?.id, "b1");
  assert.equal(
    saves.filter((s) => s.fileKey === "file-b").length,
    0,
    "completed load must not leave a mid-load partial on disk",
  );
});

test("async load does not flash Contoso seed before disk rows arrive", async () => {
  const { mod } = await loadLedgerModule();
  mod.resetHistoryLedgerForTests();

  let release;
  const gate = new Promise((resolve) => {
    release = resolve;
  });
  mod.setHistoryPersistBridge({
    load: async () => {
      await gate;
      return [sampleChange("disk1", "From Disk")];
    },
    save: async () => true,
  });

  // Start from Contoso seed (empty session), then load a file with disk rows.
  assert.equal(mod.isShowingHistorySeed(), true);
  assert.ok(mod.getLedgerChanges().length > 0);

  const pending = mod.loadHistoryForFile("contoso-sales");
  for (let i = 0; i < 20 && !mod.isHistoryLedgerLoading(); i += 1) {
    await Promise.resolve();
  }
  assert.equal(mod.isHistoryLedgerLoading(), true);
  assert.equal(mod.isShowingHistorySeed(), false);
  assert.equal(mod.getLedgerChanges().length, 0, "must not show DEMO while load is in flight");

  release();
  assert.equal(await pending, "disk");
  assert.equal(mod.isHistoryLedgerLoading(), false);
  assert.equal(mod.isShowingHistorySeed(), false);
  assert.equal(mod.getLedgerChanges()[0]?.id, "disk1");
});
