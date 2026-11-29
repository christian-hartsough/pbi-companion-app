// T-04, step 4: bundle the two chat pages into classic scripts that load from a file:// page (as in step 3).
//
// Output, in ../web4/dist (not committed; run `npm ci` then `npm run build` in this folder):
// - assistant-ui.js: assistant-ui with its AG-UI runtime, fed by our bridge agent, with markdown;
// - custom.js: a thin page of our own, with marked and DOMPurify for markdown;
// - meters.js: step 3's meters, copied;
// - sizes.json: each bundle's size, and the npm packages that ended up inside it.
import * as esbuild from "esbuild";
import { copyFileSync, mkdirSync, statSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const out = join(here, "..", "web4", "dist");
mkdirSync(out, { recursive: true });
const common = { bundle: true, minify: true, format: "iife", target: "es2022", logLevel: "warning", legalComments: "none",
                 jsx: "automatic", define: { "process.env.NODE_ENV": '"production"' }, metafile: true };

function packagesIn(metafile) {  // the npm packages a bundle actually contains, from esbuild's list of inputs
  const names = new Set();
  for (const path of Object.keys(metafile.inputs)) {
    const match = path.match(/node_modules\/((?:@[^/]+\/)?[^/]+)/g);
    if (match) { names.add(match[match.length - 1].replace("node_modules/", "")); }
  }
  return [...names].sort();
}

const sizes = {};
for (const [name, entry] of [["assistant-ui", "src/assistant-ui.jsx"], ["custom", "src/custom.js"]]) {
  const result = await esbuild.build({ ...common, entryPoints: [join(here, entry)], outfile: join(out, `${name}.js`) });
  const packages = packagesIn(result.metafile);
  sizes[name] = { js_bytes: statSync(join(out, `${name}.js`)).size, packages: packages.length, package_names: packages };
}
copyFileSync(join(here, "..", "web3", "meters.js"), join(out, "meters.js"));
writeFileSync(join(out, "sizes.json"), JSON.stringify(sizes, null, 2));
console.log("Built the chat pages into web4/dist:", Object.entries(sizes).map(([k, v]) => `${k} ${v.js_bytes} bytes`).join(", "));
