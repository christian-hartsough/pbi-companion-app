/**
 * Drive the built workbench (interface/dist/workbench) and record it.
 * Recording-only: hides the Demo badge and scrubs words that must not
 * appear in the video. Does not change product source.
 *
 *   node capture/record.mjs --probe   # model still + layout proof
 *   node capture/record.mjs --take    # full walk, writes capture/take.webm + marks.json
 */
import {spawn} from "node:child_process";
import {mkdirSync, writeFileSync} from "node:fs";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {chromium} from "playwright";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const repo = path.resolve(root, "../..");
const workbench = path.join(repo, "interface", "dist", "workbench");
const outDir = path.join(here, "out");
const probe = process.argv.includes("--probe");
const port = 8765;

const SCRUB = `(() => {
  const word = (s) => s
    .replace(/\\bContoso(?:['’]s)?\\b/gi, "")
    .replace(/\\bThrowaway(?:\\s+Model)?\\b/gi, "")
    .replace(/\\bDemo\\b/gi, "")
    .replace(/\\s{2,}/g, " ")
    .replace(/\\s+([,.:;])/g, "$1")
    .replace(/^\\s+|\\s+$/g, "");
  function scrub(node) {
    if (!node) return;
    if (node.nodeType === 3) {
      const next = word(node.nodeValue || "");
      if (next !== (node.nodeValue || "")) node.nodeValue = next;
      return;
    }
    if (node.nodeType !== 1) return;
    const el = node;
    if (el.id === "launch-demo-badge" || el.id === "model-file-banner") {
      el.hidden = true;
      el.style.setProperty("display", "none", "important");
    }
    if (el.id === "launch-projects-hint" && el.textContent !== "Projects open in Power BI Desktop.") {
      el.textContent = "Projects open in Power BI Desktop.";
    }
    if (el.matches && el.matches(".launch-project-path")) {
      el.style.setProperty("display", "none", "important");
    }
    const pid = el.getAttribute && el.getAttribute("data-project-id");
    if (pid === "throwaway-model") {
      const li = el.closest("li") || el;
      li.style.setProperty("display", "none", "important");
    }
    if (el.tagName === "OPTION" && (el.value === "throwaway-model" || /throwaway/i.test(el.textContent || ""))) {
      el.remove();
      return;
    }
    for (const attr of ["title", "aria-label", "placeholder"]) {
      if (!el.getAttribute) break;
      const v = el.getAttribute(attr);
      if (v && /contoso|throwaway|\\bdemo\\b/i.test(v)) el.setAttribute(attr, word(v));
    }
    if (el.classList && el.classList.contains("is-demo-mode")) el.classList.remove("is-demo-mode");
    if (el.tagName === "TEXTAREA" || (el.tagName === "INPUT" && el.type !== "checkbox" && el.type !== "radio")) {
      const v = el.value || "";
      if (/contoso|throwaway|\\bdemo\\b/i.test(v)) {
        const next = word(v);
        if (next !== v) el.value = next;
      }
    }
    for (const child of [...el.childNodes]) scrub(child);
  }
  const obs = new MutationObserver(() => run());
  function run() {
    obs.disconnect();
    scrub(document.documentElement);
    if (document.documentElement) {
      obs.observe(document.documentElement, {subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ["class", "hidden"]});
    }
  }
  const start = () => run();
  const style = document.createElement("style");
  style.textContent = ".workbench-chrome.is-demo-mode .rune-name::after{content:none!important}#launch-demo-badge,#model-file-banner,.launch-project-path{display:none!important}";
  const mount = () => {
    if (document.head && !style.parentNode) document.head.appendChild(style);
  };
  if (document.head) mount();
  else addEventListener("DOMContentLoaded", mount);
  if (document.documentElement) start();
  else addEventListener("DOMContentLoaded", start);
})();`;

function serve() {
  const child = spawn("python3", ["-m", "http.server", String(port), "--bind", "127.0.0.1"], {
    cwd: workbench,
    stdio: "ignore",
  });
  return child;
}

async function forbidden(page) {
  return page.evaluate(() => {
    const text = document.body ? document.body.innerText : "";
    const hits = [];
    if (/contoso/i.test(text)) hits.push("Contoso");
    if (/throwaway/i.test(text)) hits.push("Throwaway");
    if (/\bdemo\b/i.test(text)) hits.push("demo");
    const badge = document.getElementById("launch-demo-badge");
    const banner = document.getElementById("model-file-banner");
    return {
      hits,
      badgeShown: !!(badge && !badge.hidden && badge.getClientRects().length),
      bannerShown: !!(banner && !banner.hidden && banner.getClientRects().length),
      sample: text.replace(/\s+/g, " ").slice(0, 400),
    };
  });
}

async function modelProof(page) {
  return page.evaluate(() => {
    const nodes = [...document.querySelectorAll("#model-diagram .model-node")];
    const lines = [...document.querySelectorAll("#model-edges line.model-edge")];
    const fields = document.querySelectorAll("#fields-fact-sales li").length;
    const nodeBoxes = nodes.map((n) => {
      const r = n.getBoundingClientRect();
      return {id: n.id, w: Math.round(r.width), h: Math.round(r.height), x: Math.round(r.x), y: Math.round(r.y), name: n.querySelector(".model-node-name")?.textContent || ""};
    });
    const lineLens = lines.map((l) => {
      const x1 = Number(l.getAttribute("x1"));
      const y1 = Number(l.getAttribute("y1"));
      const x2 = Number(l.getAttribute("x2"));
      const y2 = Number(l.getAttribute("y2"));
      return Math.round(Math.hypot(x2 - x1, y2 - y1));
    });
    const diagram = document.getElementById("model-diagram");
    const dr = diagram ? diagram.getBoundingClientRect() : null;
    return {
      nodeCount: nodes.length,
      lineCount: lines.length,
      factFields: fields,
      nodeBoxes,
      lineLens,
      diagram: dr ? {w: Math.round(dr.width), h: Math.round(dr.height)} : null,
    };
  });
}

async function main() {
  mkdirSync(outDir, {recursive: true});
  const server = serve();
  await new Promise((r) => setTimeout(r, 300));
  const browser = await chromium.launch({
    headless: true,
    executablePath: "/usr/bin/google-chrome-stable",
    args: ["--no-sandbox", "--disable-dev-shm-usage"],
  });
  const context = await browser.newContext({
    viewport: {width: 1920, height: 1080},
    deviceScaleFactor: 1,
    recordVideo: probe ? undefined : {dir: outDir, size: {width: 1920, height: 1080}},
  });
  const page = await context.newPage();
  const videoT0 = Date.now();
  const marks = [];
  const mark = async (id, sel) => {
    let box = null;
    if (sel) {
      const loc = page.locator(sel).first();
      if (await loc.count()) box = await loc.boundingBox();
    }
    marks.push({id, sec: (Date.now() - videoT0) / 1000, box});
  };
  await page.addInitScript(SCRUB);
  const hold = (ms) => page.waitForTimeout(probe ? Math.min(ms, 400) : ms);

  try {
    await page.goto(`http://127.0.0.1:${port}/index.html`, {waitUntil: "networkidle"});
    await page.addStyleTag({
      content:
        ".workbench-chrome.is-demo-mode .rune-name::after{content:none!important;display:none!important}" +
        "#launch-demo-badge,#model-file-banner,.launch-project-path{display:none!important}",
    });
    await page.waitForSelector("#launch-welcome:not([hidden])");
    await page.waitForSelector(".launch-project-option");
    await mark("greet", "#launch-session");
    await hold(5600);
    let gate = await forbidden(page);
    if (gate.hits.length || gate.badgeShown) {
      throw new Error("Greeting shows forbidden words: " + JSON.stringify(gate));
    }
    await mark("launch-click");
    await page.click("#launch-session");
    await page.waitForSelector("body.session-active");
    await page.waitForSelector("#takeover-hero:not([hidden])");
    await mark("chat", "#log");
    await hold(2800);
    await page.click('[data-starter="app-tour"]');
    await page.waitForFunction(() => document.querySelectorAll("#log .bubble").length >= 1);
    await hold(5200);
    gate = await forbidden(page);
    if (gate.hits.length) throw new Error("Chat shows forbidden words: " + JSON.stringify(gate));

    await page.evaluate(() => window.workbench.exitTakeover());
    await page.evaluate(() => window.workbench.switchStage("standards"));
    await page.waitForSelector("#stage-standards:not([hidden])");
    await page.click('[data-std-section="model"]');
    await page.waitForFunction(() => {
      const box = document.getElementById("standards-editor");
      const v = box && "value" in box ? box.value : "";
      return /PascalCase/.test(v) && !/contoso/i.test(v);
    });
    await mark("standards", "#standards-editor");
    await hold(7500);
    gate = await forbidden(page);
    if (gate.hits.length) throw new Error("Standards shows forbidden words: " + JSON.stringify(gate));

    await page.evaluate(() => window.workbench.switchStage("model"));
    await page.waitForSelector("#stage-model:not([hidden])");
    await page.evaluate(() => window.workbench.fitModelCamera());
    await page.waitForTimeout(500);
    for (const id of ["fact-sales", "dim-date", "dim-product"]) {
      const open = await page.getAttribute(`.model-node-chevron[data-table-expand="${id}"]`, "aria-expanded");
      if (open !== "true") {
        await page.click(`.model-node-chevron[data-table-expand="${id}"]`);
        await page.waitForTimeout(150);
      }
    }
    await page.evaluate(() => window.workbench.fitModelCamera());
    await page.waitForTimeout(700);
    const proof = await modelProof(page);
    writeFileSync(path.join(outDir, "model-proof.json"), JSON.stringify(proof, null, 2));
    await page.screenshot({path: path.join(outDir, "model-settled.png")});
    const ok =
      proof.nodeCount >= 3 &&
      proof.lineCount >= 2 &&
      proof.factFields >= 4 &&
      proof.lineLens.every((n) => n > 40) &&
      proof.nodeBoxes.every((n) => n.w > 80 && n.h > 120) &&
      proof.diagram &&
      proof.diagram.w > 400;
    if (!ok) {
      console.error("MODEL_STAGE_FAILED");
      console.error(JSON.stringify(proof, null, 2));
      process.exitCode = 2;
      return;
    }
    const demoAfter = await page.evaluate(() => getComputedStyle(document.querySelector(".rune-name"), "::after").content);
    if (demoAfter && /demo/i.test(demoAfter)) {
      throw new Error("Demo badge pseudo-element still visible: " + demoAfter);
    }
    await mark("model", "#model-canvas");
    await hold(11000);
    gate = await forbidden(page);
    if (gate.hits.length || gate.bannerShown) {
      throw new Error("Model shows forbidden words: " + JSON.stringify(gate));
    }
    if (probe) {
      console.log("MODEL_OK");
      console.log(JSON.stringify(proof, null, 2));
      return;
    }

    await page.evaluate(() => window.workbench.switchStage("code"));
    await page.waitForSelector("#stage-code:not([hidden]) #code-draft");
    await mark("code", "#code-draft");
    await hold(2200);
    await page.click("#input");
    await page.locator("#input").pressSequentially("rewrite this to SUMX", {delay: 35});
    await page.click("#send");
    await page.waitForFunction(() => (document.getElementById("code-draft") || {}).value?.includes("SUMX"));
    await page.waitForFunction(() => document.getElementById("code-undo") && !document.getElementById("code-undo").disabled);
    await mark("code-rewritten");
    await hold(2600);
    await page.click("#code-undo");
    await page.waitForFunction(() => !(document.getElementById("code-draft") || {}).value?.includes("SUMX"));
    await mark("code-undo", "#code-undo");
    await hold(2200);
    gate = await forbidden(page);
    if (gate.hits.length) throw new Error("Code shows forbidden words: " + JSON.stringify(gate));

    await page.evaluate(() => window.workbench.switchStage("history"));
    await page.waitForSelector("#stage-history:not([hidden]) [data-history-id]");
    await page.click("[data-history-id]");
    await page.waitForSelector("#history-inspector:not([hidden])");
    await mark("history", "#history-log-list");
    await hold(8500);
    gate = await forbidden(page);
    if (gate.hits.length) throw new Error("History shows forbidden words: " + JSON.stringify(gate));

    await page.evaluate(() => window.workbench.switchStage("health"));
    await page.waitForFunction(() => {
      const panel = document.getElementById("health-model");
      if (!panel) return false;
      const text = panel.innerText || "";
      return !/Loading local audit/.test(text) && text.trim().length > 40;
    });
    await mark("health", "#health-model");
    await hold(8500);
    gate = await forbidden(page);
    if (gate.hits.length) throw new Error("Health shows forbidden words: " + JSON.stringify(gate));
    await page.screenshot({path: path.join(outDir, "health.png")});
    await mark("end");
    writeFileSync(path.join(outDir, "marks.json"), JSON.stringify(marks, null, 2));
    console.log("TAKE_OK", JSON.stringify(marks));
  } finally {
    const video = page.video();
    await context.close();
    if (video) {
      const src = await video.path();
      const dest = path.join(outDir, "take.webm");
      const {renameSync} = await import("node:fs");
      try {
        renameSync(src, dest);
      } catch {
        const {copyFileSync} = await import("node:fs");
        copyFileSync(src, dest);
      }
      console.log("video", dest);
    }
    await browser.close();
    server.kill();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
