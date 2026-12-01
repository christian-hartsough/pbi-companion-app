// Bundle the product chat page and Monaco DAX editor into classic scripts under dist/ (file:// safe).
import * as esbuild from "esbuild";
import { copyFileSync, mkdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const dist = join(here, "dist");
rmSync(dist, { recursive: true, force: true });

const chatOut = join(dist, "chat");
const editorOut = join(dist, "editor");
const workbenchOut = join(dist, "workbench");
mkdirSync(chatOut, { recursive: true });
mkdirSync(editorOut, { recursive: true });
mkdirSync(workbenchOut, { recursive: true });

const common = {
  bundle: true,
  minify: true,
  format: "iife",
  target: "es2022",
  logLevel: "warning",
  legalComments: "none",
};

// ---- Chat (marked + DOMPurify only) -----------------------------------------------------------------------
await esbuild.build({
  ...common,
  entryPoints: [join(here, "chat/src/custom.ts")],
  outfile: join(chatOut, "custom.js"),
  define: { "process.env.NODE_ENV": '"production"' },
});
copyFileSync(join(here, "editor/src/meters.ts"), join(chatOut, "meters.js")); // classic IIFE script as-is
copyFileSync(join(here, "chat/chat.css"), join(chatOut, "chat.css"));
for (const name of ["index.html", "strict.html"]) {
  copyFileSync(join(here, "chat", name), join(chatOut, name));
}

// ---- Editor (Monaco 0.57.0 + Blob worker) ------------------------------------------------------------------
const monacoEntry = [
  'import * as monaco from "monaco-editor/editor/editor.api.js";',
  'import "monaco-editor/features/register.all.js";',
  "globalThis.monaco = monaco;",
].join("\n");
await esbuild.build({
  ...common,
  stdin: { contents: monacoEntry, resolveDir: here, loader: "js" },
  outfile: join(editorOut, "editor.js"),
  loader: { ".ttf": "file" },
  assetNames: "[name]",
});
await esbuild.build({
  ...common,
  entryPoints: [join(here, "node_modules/monaco-editor/esm/vs/editor/editor.worker.start.js")],
  outfile: join(editorOut, "editor.worker.js"),
});
writeFileSync(
  join(editorOut, "editor-worker-source.js"),
  "window.MONACO_EDITOR_WORKER_SOURCE = " +
    JSON.stringify(readFileSync(join(editorOut, "editor.worker.js"), "utf8")) +
    ";\n",
);
for (const name of ["meters.ts", "dax.ts", "editor-page.ts"]) {
  const base = name.replace(/\.ts$/, ".js");
  copyFileSync(join(here, "editor/src", name), join(editorOut, base));
}
copyFileSync(join(here, "editor/editor-page.css"), join(editorOut, "editor-page.css"));
for (const name of ["index.html", "strict.html"]) {
  copyFileSync(join(here, "editor", name), join(editorOut, name));
}

// ---- Workbench (Rune band + stage host; shared tokens) ----------------------------------------------------
await esbuild.build({
  ...common,
  entryPoints: [join(here, "workbench/src/workbench.ts")],
  outfile: join(workbenchOut, "workbench.js"),
});
copyFileSync(join(here, "editor/src/meters.ts"), join(workbenchOut, "meters.js"));
copyFileSync(join(here, "shared/tokens.css"), join(workbenchOut, "tokens.css"));
copyFileSync(join(here, "shared/rune-mark.svg"), join(workbenchOut, "rune-mark.svg"));
copyFileSync(join(here, "shared/rune-mascot-greet.png"), join(workbenchOut, "rune-mascot-greet.png"));
copyFileSync(join(here, "workbench/workbench.css"), join(workbenchOut, "workbench.css"));
for (const name of ["index.html", "strict.html"]) {
  copyFileSync(join(here, "workbench", name), join(workbenchOut, name));
}
// Shared tokens also land next to chat/editor for gradual adoption.
copyFileSync(join(here, "shared/tokens.css"), join(chatOut, "tokens.css"));
copyFileSync(join(here, "shared/tokens.css"), join(editorOut, "tokens.css"));

const chatBytes = statSync(join(chatOut, "custom.js")).size;
const editorBytes = statSync(join(editorOut, "editor.js")).size;
const workbenchBytes = statSync(join(workbenchOut, "workbench.js")).size;
console.log(
  `Built interface/dist: chat custom.js ${chatBytes} bytes, editor.js ${editorBytes} bytes, ` +
    `workbench.js ${workbenchBytes} bytes`,
);
