// T-04, step 3: bundle Monaco's module build into classic scripts that load from a file:// page.
//
// Why: pages from file:// can't load ES modules (step 1), and Monaco deprecated its plain-script (AMD) build in
// 0.53 (its CHANGELOG), so the supported route is its module build through a bundler.
//
// Output, in ../web3/dist (not committed; run `npm ci` then `npm run build` in this folder):
// - editor.js and editor.css: the editor with every editor feature but no language services. The page adds DAX.
// - codicon.ttf: the icon font the stylesheet uses.
// - editor-worker-source.js: the editor's worker as text. A file:// page can't start a worker from a file, so the
//   page makes a Blob worker from this text.
import * as esbuild from "esbuild";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const out = join(here, "..", "web3", "dist");
mkdirSync(out, { recursive: true });
const common = { bundle: true, minify: true, format: "iife", target: "es2022", logLevel: "warning", legalComments: "none" };
const entry = [
  'import * as monaco from "monaco-editor/editor/editor.api.js";',
  'import "monaco-editor/features/register.all.js";',  // every editor feature: suggestions, hover, find, folding...
  "globalThis.monaco = monaco;",
].join("\n");

await esbuild.build({ ...common, stdin: { contents: entry, resolveDir: here, loader: "js" },
                      outfile: join(out, "editor.js"), loader: { ".ttf": "file" }, assetNames: "[name]" });
await esbuild.build({ ...common, entryPoints: [join(here, "node_modules", "monaco-editor", "esm", "vs", "editor",
                                                    "editor.worker.start.js")],
                      outfile: join(out, "editor.worker.js") });
writeFileSync(join(out, "editor-worker-source.js"), "window.MONACO_EDITOR_WORKER_SOURCE = " +
              JSON.stringify(readFileSync(join(out, "editor.worker.js"), "utf8")) + ";\n");
console.log("Built Monaco into web3/dist.");
