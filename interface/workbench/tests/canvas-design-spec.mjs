/** Offline Node checks for Canvas Phase 1 design-spec + prompt determinism. */

import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import * as esbuild from "esbuild";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..");

async function loadBundle() {
  const result = await esbuild.build({
    entryPoints: [join(root, "src/design-spec.ts")],
    bundle: true,
    write: false,
    format: "cjs",
    platform: "node",
    target: "node18",
  });
  const require = createRequire(import.meta.url);
  const module = { exports: {} };
  const code = result.outputFiles[0].text;
  // eslint-disable-next-line no-new-func
  Function("require", "module", "exports", code)(require, module, module.exports);
  return module.exports;
}

async function loadPrompt() {
  const result = await esbuild.build({
    entryPoints: [join(root, "src/prompt-compiler.ts")],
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

const ds = await loadBundle();
const pc = await loadPrompt();

const spec = ds.defaultDesignSpec();
assert.equal(spec.schema_version, 1);
assert.ok(spec.elements.some((e) => e.id === "sales_trend" && e.locked));

const box = ds.normalizePosition({ x: -1, y: 0.9, width: 0.3, height: 0.3 });
assert.equal(box.x, 0);
assert.ok(box.y + box.height <= 1);

assert.throws(() => ds.validateDesignSpec({ ...spec, elements: [{ ...spec.elements[0], type: "nope" }] }));

const locked = spec.elements.find((e) => e.locked);
assert.throws(() =>
  ds.applyElementPatch(spec, locked.id, { position: { x: 0.1, y: 0.1, width: 0.2, height: 0.2 } }),
);

const a = pc.compilePrompt(spec, "tighten KPI");
const b = pc.compilePrompt(spec, "tighten KPI");
assert.equal(a, b);
assert.ok(a.indexOf("Dashboard objective:") < a.indexOf("Visual inventory:"));
assert.ok(a.includes("application chrome"));

const fp = ds.specFingerprint(spec);
const moved = ds.applyElementPatch(spec, "kpi_revenue", {
  position: { x: 0.2, y: 0.1, width: 0.25, height: 0.15 },
});
assert.equal(ds.isPreviewStale(fp, fp), false);
assert.equal(ds.isPreviewStale(ds.specFingerprint(moved), fp), true);

const md = pc.buildBlueprintMarkdown(spec);
assert.ok(md.includes("Concept mockup · illustrative data"));
assert.ok(md.includes("Phase 1 ends at Approve"));

console.log("canvas-design-spec.mjs: ok");
