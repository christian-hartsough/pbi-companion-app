#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";
import {fileURLToPath} from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const repo = path.resolve(root, "../..");
const dest = path.join(root, "remotion", "public", "images");
const srcDir = path.join(repo, "interface", "shared");
const files = [
  "rune-logo-r-polished.png",
  "rune-mascot-full.png",
  "rune-mascot-dock.png",
  "rune-mascot-greet.png",
];

fs.mkdirSync(dest, {recursive: true});
for (const name of files) {
  const from = path.join(srcDir, name);
  const to = path.join(dest, name);
  if (!fs.existsSync(from)) {
    throw new Error(`Missing product asset: ${from}`);
  }
  fs.copyFileSync(from, to);
  console.log(`copied ${name}`);
}
