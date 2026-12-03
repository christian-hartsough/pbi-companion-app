/** Offline Node checks for Read only / Auto approve gates + Code History object keys. */

import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import * as esbuild from "esbuild";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..");

async function loadPermissions() {
  const result = await esbuild.build({
    entryPoints: [join(root, "src/rune-permissions.ts")],
    bundle: true,
    write: false,
    format: "cjs",
    platform: "node",
    target: "node18",
  });
  const require = createRequire(import.meta.url);
  const module = { exports: {} };
  const code = result.outputFiles[0].text;
  Function("require", "module", "exports", code)(require, module, module.exports);
  return module.exports;
}

const mod = await loadPermissions();

const base = { readOnly: true, autoApprove: false, fullDataAccess: false };

// Mutual exclusion: turning Read only on clears Auto approve.
{
  const next = mod.applyPermissionPatch(
    { ...base, readOnly: false, autoApprove: true },
    { readOnly: true },
  );
  assert.equal(next.readOnly, true);
  assert.equal(next.autoApprove, false);
}

// Mutual exclusion: turning Auto approve on clears Read only.
{
  const next = mod.applyPermissionPatch({ ...base }, { autoApprove: true });
  assert.equal(next.autoApprove, true);
  assert.equal(next.readOnly, false);
}

// Full data access is independent of Read only.
{
  const next = mod.applyPermissionPatch({ ...base }, { fullDataAccess: true });
  assert.equal(next.readOnly, true);
  assert.equal(next.fullDataAccess, true);
  assert.equal(mod.demoWritesAllowed(next), false);
}

assert.equal(mod.demoWritesAllowed({ readOnly: true }), false);
assert.equal(mod.demoWritesAllowed({ readOnly: false }), true);
assert.match(mod.demoWriteBlockedMessage("Apply"), /Read only on.*Apply/);

// History object keys track the open calc (not stuck on Sales Amount).
assert.equal(mod.historyObjectKeyForCalc(null), "measure:draft");
assert.equal(
  mod.historyObjectKeyForCalc({ id: "sales-amount", kind: "measure" }),
  "measure:sales-amount",
);
assert.equal(
  mod.historyObjectKeyForCalc({ id: "throwaway-test-value", kind: "measure" }),
  "measure:throwaway-test-value",
);
assert.equal(
  mod.historyObjectKeyForCalc({ id: "throwaway-fact-flag", kind: "column" }),
  "column:throwaway-fact-flag",
);

assert.equal(mod.formulaToolWrites("remove-comments"), true);
assert.equal(mod.formulaToolWrites("compare"), false);
assert.equal(mod.formulaToolWrites("optimize"), false);

console.log("honesty-gates: ok");
