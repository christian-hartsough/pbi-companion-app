/** Offline Node checks for Rune band density helpers (B-14 measured-fit collapse). */

import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import * as esbuild from "esbuild";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..");

async function loadBandChrome() {
  const result = await esbuild.build({
    entryPoints: [join(root, "src/band-chrome.ts")],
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

const mod = await loadBandChrome();

{
  const a = { left: 0, right: 100, top: 0, bottom: 20 };
  const b = { left: 90, right: 200, top: 0, bottom: 20 };
  assert.equal(mod.overlapArea(a, b), 10 * 20);
  assert.equal(mod.gapBetween(a, b), -10);
}

{
  const a = { left: 0, right: 100, top: 0, bottom: 20 };
  const b = { left: 116, right: 200, top: 0, bottom: 20 };
  assert.equal(mod.overlapArea(a, b), 0);
  assert.equal(mod.gapBetween(a, b), 16);
  assert.equal(mod.densityFits({ gap: 16, overlap: 0, selectTruncated: false, minGap: 16 }, "full"), true);
}

{
  // Jammed against nav: escalate past full even with zero overlap area.
  assert.equal(
    mod.densityFits({ gap: 10, overlap: 0, selectTruncated: false, minGap: 16 }, "full"),
    false,
  );
  // Truncated file name while Connected word still shown → hide the word.
  assert.equal(
    mod.densityFits({ gap: 20, overlap: 0, selectTruncated: true, minGap: 16 }, "full"),
    false,
  );
  // After Connected is hidden, truncation alone must not force icon-only stages
  // on a wide band (pill max-width caps the select either way).
  assert.equal(
    mod.densityFits({ gap: 20, overlap: 0, selectTruncated: true, minGap: 16 }, "hide-word"),
    true,
  );
  assert.equal(
    mod.densityFits({ gap: 20, overlap: 0, selectTruncated: true, minGap: 16 }, "compact"),
    true,
  );
}

{
  assert.equal(mod.nextDensity("full"), "hide-word");
  assert.equal(mod.nextDensity("hide-word"), "compact");
  assert.equal(mod.nextDensity("compact"), "tight");
  assert.equal(mod.nextDensity("tight"), null);
}

{
  assert.deepEqual([...mod.BAND_DENSITY_CLASSES.compact], ["band-hide-word", "band-compact"]);
}

console.log("band-chrome-density: ok");
