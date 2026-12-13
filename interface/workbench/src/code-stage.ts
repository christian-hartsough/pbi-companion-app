/** Code stage: formula rail, toolbelt, inspect tabs, History stage glue. */

import { $ } from "./dom";
import {
  FULL_DATA_REQUIRED_MSG,
  appendBubble,
  assertDemoWrite,
  apiCall,
  current,
  demoMode,
  exitTakeover,
  getRunePermissions,
  openProjects,
  pbiMode,
  runePermissions,
  selectedProjectId,
  sendChatMessage,
  setPose,
  setStatus,
  switchStage,
  takeover,
} from "./workbench-runtime";
import { MAINTENANCE_PLAN_PROMPT } from "./model-health";
import {
  CHAT_ACTION_CARDS,
  CHAT_SUGGESTION_PROMPTS,
  TAKEOVER_STARTERS,
} from "./dock-chat";
import {
  DEMO_HISTORY_CHANGES,
  buildExpressionDiff,
  changesForObject,
  filterChanges,
  findChange,
  formatHistoryShortDate,
  formatHistoryTime,
  getActiveHistoryFileKey,
  getLedgerChanges,
  groupChangesByDay,
  isShowingHistorySeed,
  kindGlyph,
  loadHistoryForFile,
  onHistoryLedgerChange,
  persistHistoryLedger,
  recordHistoryBatch,
  recordHistoryChange,
  setHistoryPersistBridge,
  statusLabel,
  versionsForObject,
  type HistoryChange,
  type HistoryRecordInput,
  type SourceFilter,
} from "./history-ledger";
import {
  formulaToolWrites,
  historyObjectKeyForCalc,
} from "./rune-permissions";

const CODE_AI_ACTION_PROMPTS = [
  "Improve this formula",
  "Explain this formula",
  "Optimize this formula",
] as const;

export type CodeCalcKind = "measure" | "column";
export type CodeCalc = {
  id: string;
  kind: CodeCalcKind;
  name: string;
  table?: string;
  formula: string;
  ref: string;
};

/** Demo calc catalogs keyed by connected launch project id. */
export const DEMO_CALCS_BY_PROJECT: Record<string, CodeCalc[]> = {
  "contoso-sales": [
    {
      id: "sales-amount",
      kind: "measure",
      name: "Sales Amount",
      formula: "Sales Amount =\nSUM ( 'Fact Sales'[Amount] )",
      ref: "[Sales Amount]",
    },
    {
      id: "cost-amount",
      kind: "measure",
      name: "Cost Amount",
      formula: "Cost Amount =\nSUM ( 'Fact Sales'[Cost] )",
      ref: "[Cost Amount]",
    },
    {
      id: "gross-margin",
      kind: "measure",
      name: "Gross Margin",
      formula: "Gross Margin =\n[Sales Amount] - [Cost Amount]",
      ref: "[Gross Margin]",
    },
    {
      id: "margin-pct",
      kind: "measure",
      name: "Margin %",
      formula: "Margin % =\nDIVIDE ( [Gross Margin], [Sales Amount] )",
      ref: "[Margin %]",
    },
    {
      id: "order-count",
      kind: "measure",
      name: "Order Count",
      formula: "Order Count =\nDISTINCTCOUNT ( 'Fact Sales'[OrderId] )",
      ref: "[Order Count]",
    },
    {
      id: "returns",
      kind: "measure",
      name: "Returns",
      formula: "Returns =\nCALCULATE ( SUM ( 'Fact Sales'[Amount] ), 'Fact Sales'[Amount] < 0 )",
      ref: "[Returns]",
    },
    {
      id: "quantity-sold",
      kind: "measure",
      name: "Quantity Sold",
      formula: "Quantity Sold =\nSUM ( 'Fact Sales'[Quantity] )",
      ref: "[Quantity Sold]",
    },
    {
      id: "discount-total",
      kind: "measure",
      name: "Discount Total",
      formula: "Discount Total =\nSUM ( 'Fact Sales'[DiscountAmount] )",
      ref: "[Discount Total]",
    },
    {
      id: "avg-unit-price",
      kind: "measure",
      name: "Average Unit Price",
      formula: "Average Unit Price =\nAVERAGE ( 'Fact Sales'[UnitPrice] )",
      ref: "[Average Unit Price]",
    },
    {
      id: "customer-count",
      kind: "measure",
      name: "Customer Count",
      formula: "Customer Count =\nDISTINCTCOUNT ( 'Fact Sales'[CustomerKey] )",
      ref: "[Customer Count]",
    },
    {
      id: "sales-ytd",
      kind: "measure",
      name: "Sales YTD",
      formula:
        "Sales YTD =\nTOTALYTD ( [Sales Amount], 'Dim Date'[Date] )",
      ref: "[Sales YTD]",
    },
    {
      id: "prior-year-sales",
      kind: "measure",
      name: "Prior Year Sales",
      formula:
        "Prior Year Sales =\nCALCULATE ( [Sales Amount], SAMEPERIODLASTYEAR ( 'Dim Date'[Date] ) )",
      ref: "[Prior Year Sales]",
    },
    {
      id: "fact-margin",
      kind: "column",
      name: "Margin",
      table: "Fact Sales",
      formula: "Margin =\n'Fact Sales'[Amount] - 'Fact Sales'[Cost]",
      ref: "'Fact Sales'[Margin]",
    },
    {
      id: "fact-line-total",
      kind: "column",
      name: "Line Total",
      table: "Fact Sales",
      formula: "Line Total =\n'Fact Sales'[Quantity] * 'Fact Sales'[UnitPrice]",
      ref: "'Fact Sales'[Line Total]",
    },
    {
      id: "dim-date-year",
      kind: "column",
      name: "Year",
      table: "Dim Date",
      formula: "Year =\nYEAR ( 'Dim Date'[Date] )",
      ref: "'Dim Date'[Year]",
    },
    {
      id: "dim-date-quarter",
      kind: "column",
      name: "Quarter Label",
      table: "Dim Date",
      formula: "Quarter Label =\n\"Q\" & 'Dim Date'[Quarter]",
      ref: "'Dim Date'[Quarter Label]",
    },
    {
      id: "dim-product-brand",
      kind: "column",
      name: "Brand",
      table: "Dim Product",
      formula: "Brand =\n'Dim Product'[Brand]",
      ref: "'Dim Product'[Brand]",
    },
    {
      id: "dim-product-category-path",
      kind: "column",
      name: "Category Path",
      table: "Dim Product",
      formula:
        "Category Path =\n'Dim Product'[Category] & \" > \" & 'Dim Product'[Subcategory]",
      ref: "'Dim Product'[Category Path]",
    },
  ],
  "throwaway-model": [
    {
      id: "throwaway-test-value",
      kind: "measure",
      name: "Test Value 2",
      formula: "Test Value 2 =\n7",
      ref: "[Test Value 2]",
    },
    {
      id: "throwaway-row-count",
      kind: "measure",
      name: "Row Count",
      formula: "Row Count =\nCOUNTROWS ( Fact )",
      ref: "[Row Count]",
    },
    {
      id: "throwaway-fact-flag",
      kind: "column",
      name: "Is Active",
      table: "Fact",
      formula: "Is Active =\nTRUE ()",
      ref: "Fact[Is Active]",
    },
  ],
};

/** Live Desktop calcs keyed by project id; Contoso DEMO_CALCS_BY_PROJECT stays for demo. */
const LIVE_CALCS_BY_PROJECT: Record<string, CodeCalc[]> = {};

export function activeCodeCalcs(): CodeCalc[] {
  const id = selectedProjectId || "contoso-sales";
  if (pbiMode === "live" || pbiMode === "fake") {
    if (!LIVE_CALCS_BY_PROJECT[id]) LIVE_CALCS_BY_PROJECT[id] = [];
    return LIVE_CALCS_BY_PROJECT[id];
  }
  if (!DEMO_CALCS_BY_PROJECT[id]) DEMO_CALCS_BY_PROJECT[id] = [];
  return DEMO_CALCS_BY_PROJECT[id];
}

export function applyLiveCalcs(raw: unknown) {
  const id = selectedProjectId || "live-model";
  const list: CodeCalc[] = [];
  if (Array.isArray(raw)) {
    for (const item of raw) {
      if (!item || typeof item !== "object") continue;
      const row = item as Record<string, unknown>;
      const name = String(row.name || "").trim();
      const calcId = String(row.id || name).trim();
      if (!calcId || !name) continue;
      const kind = row.kind === "column" ? "column" : "measure";
      list.push({
        id: calcId,
        kind,
        name,
        table: row.table != null ? String(row.table) : undefined,
        formula: String(row.formula || `${name} =\n`),
        ref: String(row.ref || `[${name}]`),
      });
    }
  }
  LIVE_CALCS_BY_PROJECT[id] = list;
}

export function resetCalcsToDemoFixtures() {
  for (const key of Object.keys(LIVE_CALCS_BY_PROJECT)) {
    delete LIVE_CALCS_BY_PROJECT[key];
  }
}
export function refreshCodeForConnectedFile() {
  const calcs = activeCodeCalcs();
  if (!openCodeCalcId || !calcs.some((c) => c.id === openCodeCalcId)) {
    openCodeCalcId = calcs[0]?.id || null;
  }
  renderCodeCalcs();
  if (openCodeCalcId) openCodeCalc(openCodeCalcId);
  else {
    codeHistObjectKey = historyObjectKeyForOpenCalc();
    updateCodeCalcTitle("New calculation");
    updateCodeCalcKind(null);
    renderCalcContext(null);
    renderInspectDocs(null);
    renderCodeInspectHistory();
    updateCodeResultStubs(null);
    setCodeDraftValue("", true);
  }
  const search = $("code-calc-search") as HTMLInputElement | null;
  if (search) filterCodeCalcs(search.value);
}

export const CODE_RESULT_STUBS: Record<string, { prev: string; curr: string }> = {
  "sales-amount": { prev: "$1,248,310", curr: "$1,248,310" },
  "cost-amount": { prev: "$812,044", curr: "$812,044" },
  "gross-margin": { prev: "$436,266", curr: "$436,266" },
  "margin-pct": { prev: "34.9%", curr: "34.9%" },
  "order-count": { prev: "18,442", curr: "18,442" },
  returns: { prev: "-$12,480", curr: "-$12,480" },
  "quantity-sold": { prev: "94,210", curr: "94,210" },
  "discount-total": { prev: "$38,902", curr: "$38,902" },
  "avg-unit-price": { prev: "$42.18", curr: "$42.18" },
  "customer-count": { prev: "6,104", curr: "6,104" },
  "sales-ytd": { prev: "$418,220", curr: "$418,220" },
  "prior-year-sales": { prev: "$1,102,880", curr: "$1,102,880" },
  "fact-margin": { prev: "$42.15", curr: "$42.15" },
  "fact-line-total": { prev: "$126.45", curr: "$126.45" },
  "dim-date-year": { prev: "2024", curr: "2024" },
  "dim-date-quarter": { prev: "Q3", curr: "Q3" },
  "dim-product-brand": { prev: "Contoso", curr: "Contoso" },
  "dim-product-category-path": { prev: "Computers > Laptops", curr: "Computers > Laptops" },
  "throwaway-test-value": { prev: "7", curr: "7" },
  "throwaway-row-count": { prev: "120", curr: "120" },
  "throwaway-fact-flag": { prev: "TRUE", curr: "TRUE" },
};

export type StandardsTone = "good" | "warning" | "bad";

export let openCodeCalcId: string | null = "sales-amount";
export let draftingNewCalc = false;
/** Kind / name / home table collected from chat while drafting a new calc. */
export let pendingNewCalcMeta: { kind?: CodeCalcKind; name?: string; table?: string } = {};
/** What New Calc chat is waiting for next — avoids bare-name greed. */
export type NewCalcAwait = "kind" | "name" | "table" | "ready";
export let newCalcAwait: NewCalcAwait = "ready";
export let codeHistory: string[] = [];
export let codeHistoryIndex = -1;
export let codeHistoryQuiet = false;
export let codeHistoryTimer: number | null = null;
export let codeNewCalcSerial = 0;
/** Baseline formula for Compare (opened/applied calc). */
export let codeCompareBaseline = "";

/** Efficiency Phase 1 hook — local / hybrid / ai tags (ledger lives elsewhere). */
export type ToolExecutionMode = "local" | "hybrid" | "ai";
export type FormulaToolId =
  | "enforce-standards"
  | "comment-code"
  | "remove-comments"
  | "optimize"
  | "debug"
  | "document"
  | "compare"
  | "save-snippet";
export type ToolInvocationRecord = {
  tool: FormulaToolId | string;
  mode: ToolExecutionMode;
  billed: boolean;
  path?: "deterministic" | "ai" | "storage";
  at: number;
  detail?: string;
};
export const TOOL_INVOCATION_LOG: ToolInvocationRecord[] = [];
export const TOOL_INVOCATION_LOG_MAX = 100;
export const SNIPPET_STORAGE_KEY = "rune.dax-snippets";

export function recordToolInvocation(
  tool: FormulaToolId | string,
  mode: ToolExecutionMode,
  opts?: { billed?: boolean; path?: ToolInvocationRecord["path"]; detail?: string },
) {
  const billed = opts?.billed ?? mode === "ai";
  const entry: ToolInvocationRecord = {
    tool,
    mode,
    billed,
    path: opts?.path,
    at: Date.now(),
    detail: opts?.detail,
  };
  TOOL_INVOCATION_LOG.push(entry);
  if (TOOL_INVOCATION_LOG.length > TOOL_INVOCATION_LOG_MAX) {
    TOOL_INVOCATION_LOG.splice(0, TOOL_INVOCATION_LOG.length - TOOL_INVOCATION_LOG_MAX);
  }
  document.dispatchEvent(
    new CustomEvent("rune:tool-invocation", {
      detail: { ...entry },
    }),
  );
}

export function getToolInvocationLog(): ToolInvocationRecord[] {
  return TOOL_INVOCATION_LOG.slice();
}

export function setFormulaToolActive(tool: FormulaToolId | null) {
  document.querySelectorAll<HTMLButtonElement>("[data-formula-tool]").forEach((btn) => {
    const id = btn.getAttribute("data-formula-tool");
    btn.classList.toggle("is-active", !!tool && id === tool);
  });
}

export function captureCompareBaseline(formula: string) {
  codeCompareBaseline = formula;
}

export function lineDiff(before: string, after: string): string {
  const a = before.replace(/\r\n/g, "\n").split("\n");
  const b = after.replace(/\r\n/g, "\n").split("\n");
  const max = Math.max(a.length, b.length);
  const lines: string[] = [];
  for (let i = 0; i < max; i += 1) {
    const left = a[i];
    const right = b[i];
    if (left === right) {
      if (left != null) lines.push("  " + left);
    } else {
      if (left != null) lines.push("- " + left);
      if (right != null) lines.push("+ " + right);
    }
  }
  return lines.join("\n") || "  (no differences)";
}

export function renderCompareDiff(baseline: string, current: string) {
  const pre = $("code-compare-diff");
  const note = document.querySelector(".code-compare-note");
  if (pre) pre.textContent = lineDiff(baseline, current);
  if (note) {
    note.textContent =
      baseline === current
        ? "No changes vs opened/applied baseline."
        : "Original (opened/applied) vs current draft — local compare.";
  }
}

/** Strip line and block comments; leave calculation logic unchanged (demo-safe). */
export function stripDaxComments(formula: string): string {
  let out = "";
  let i = 0;
  let inString = false;
  while (i < formula.length) {
    const ch = formula[i];
    const next = formula[i + 1];
    if (inString) {
      out += ch;
      if (ch === '"' && formula[i - 1] !== "\\") inString = false;
      i += 1;
      continue;
    }
    if (ch === '"') {
      inString = true;
      out += ch;
      i += 1;
      continue;
    }
    if (ch === "/" && next === "/") {
      while (i < formula.length && formula[i] !== "\n") i += 1;
      continue;
    }
    if (ch === "/" && next === "*") {
      i += 2;
      while (i < formula.length - 1 && !(formula[i] === "*" && formula[i + 1] === "/")) i += 1;
      i = Math.min(formula.length, i + 2);
      continue;
    }
    out += ch;
    i += 1;
  }
  return out.replace(/[ \t]+$/gm, "").replace(/\n{3,}/g, "\n\n").replace(/^\n+/, "");
}

export function balanceIssues(formula: string): string[] {
  const issues: string[] = [];
  let paren = 0;
  let bracket = 0;
  let inString = false;
  for (let i = 0; i < formula.length; i += 1) {
    const ch = formula[i];
    if (ch === '"' && formula[i - 1] !== "\\") inString = !inString;
    if (inString) continue;
    if (ch === "(") paren += 1;
    else if (ch === ")") paren -= 1;
    else if (ch === "[") bracket += 1;
    else if (ch === "]") bracket -= 1;
    if (paren < 0) {
      issues.push("Unmatched closing parenthesis");
      paren = 0;
    }
    if (bracket < 0) {
      issues.push("Unmatched closing bracket");
      bracket = 0;
    }
  }
  if (paren > 0) issues.push("Unclosed parenthesis (" + paren + ")");
  if (bracket > 0) issues.push("Unclosed bracket (" + bracket + ")");
  if (inString) issues.push("Unterminated string literal");
  if (!formula.trim()) issues.push("Empty formula");
  return issues;
}

export function staticOptimizeFindings(formula: string): string[] {
  const findings: string[] = [];
  if (/\//.test(formula) && !/DIVIDE\s*\(/i.test(formula)) {
    findings.push("Bare division — prefer DIVIDE (numerator, denominator).");
  }
  if (/SUM\s*\(\s*'[^']+'\s*\[[^\]]+\]\s*\)/i.test(formula)) {
    findings.push("Column SUM — consider SUMX ( table, expression ) when filters iterate rows.");
  }
  if (/CALCULATE\s*\([^)]*FILTER\s*\(\s*ALL\s*\(/i.test(formula)) {
    findings.push("CALCULATE + FILTER(ALL(...)) — check whether REMOVEFILTERS / ALL alone suffices.");
  }
  return findings;
}

export function formulaToolPrompt(tool: FormulaToolId, formula: string): string {
  const body = formula.trim() || "(empty formula)";
  if (tool === "comment-code") {
    return (
      "Comment Code — add business-oriented comments that explain intent / why, not what the syntax does. " +
      "Never invent unverified business context: only use meaning established in the model, documentation, or my instructions. " +
      "If intent is unknown, ask me or omit rather than fabricate.\n\n" +
      "Bad (restates the code):\n" +
      "Sales Amount =\n// Sum the Amount column in the Fact Sales table\nSUM ( 'Fact Sales'[Amount] )\n\n" +
      "Good (verified business intent):\n" +
      "Sales Amount =\n// Revenue before operating costs, used as the basis for margin reporting.\nSUM ( 'Fact Sales'[Amount] )\n\n" +
      "Open formula:\n" +
      body
    );
  }
  if (tool === "document") {
    return (
      "Document this calculation with business, technical, and usage notes. " +
      "Do not invent business meaning you cannot establish from the model, docs, or my instructions.\n\n" +
      body
    );
  }
  if (tool === "enforce-standards") {
    return (
      "Enforce Contoso Code standards on this formula: naming, formatting, and prohibited patterns. " +
      "Prefer clear deterministic fixes; call out what still needs judgment.\n\n" +
      body
    );
  }
  if (tool === "optimize") {
    return (
      "Optimize this DAX for performance. Prefer known inefficient patterns and concrete rewrites.\n\n" +
      body
    );
  }
  if (tool === "debug") {
    return (
      "Debug this formula for syntax, filter context, and logical errors. " +
      "Deterministic syntax already looked clean — focus on semantic / context issues.\n\n" +
      body
    );
  }
  return body;
}

export function routeFormulaToolToChat(tool: FormulaToolId, formula: string) {
  if (current !== "code") switchStage("code");
  sendChatMessage(formulaToolPrompt(tool, formula));
}

export type SavedSnippet = {
  id: string;
  name: string;
  formula: string;
  savedAt: string;
  skillMeta?: { pending: boolean; note: string };
};

export function loadSavedSnippets(): SavedSnippet[] {
  try {
    const raw = window.localStorage?.getItem(SNIPPET_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as SavedSnippet[]) : [];
  } catch {
    return [];
  }
}

export function persistSavedSnippets(items: SavedSnippet[]) {
  try {
    window.localStorage?.setItem(SNIPPET_STORAGE_KEY, JSON.stringify(items));
    return true;
  } catch {
    return false;
  }
}

export function runFormulaTool(tool: FormulaToolId) {
  const formula = getCodeDraft();
  setFormulaToolActive(tool);

  if (formulaToolWrites(tool) && !assertDemoWrite("use this toolbelt action")) {
    return;
  }

  if (tool === "remove-comments") {
    const next = stripDaxComments(formula);
    if (next === formula) {
      recordToolInvocation(tool, "local", {
        billed: false,
        path: "deterministic",
        detail: "no-comments",
      });
      appendBubble("assistant", "Remove Comments — nothing to strip. Local · No AI cost.");
      setStatus("No comments to remove");
      return;
    }
    setCodeDraft(next, { focus: true });
    recordToolInvocation(tool, "local", { billed: false, path: "deterministic" });
    recordCodePropertyHistory({
      title: openCodeCalcId
        ? activeCodeCalcs().find((c) => c.id === openCodeCalcId)?.name || "Formula"
        : "Formula draft",
      description: "Removed comments",
      kind: "property",
      source: "local",
      before: formula,
      after: next,
    });
    appendBubble("assistant", "Removed comments from the formula. Local · No AI cost.");
    setStatus("Comments removed");
    return;
  }

  if (tool === "compare") {
    const baseline =
      codeCompareBaseline ||
      activeCodeCalcs().find((c) => c.id === openCodeCalcId)?.formula ||
      formula;
    renderCompareDiff(baseline, formula);
    selectCodeDockTab("compare");
    recordToolInvocation(tool, "local", { billed: false, path: "deterministic" });
    appendBubble(
      "assistant",
      baseline === formula
        ? "Compare — draft matches the opened/applied baseline. Local · No AI cost."
        : "Compare — showing original vs current draft in the Compare dock. Local · No AI cost.",
    );
    setStatus("Compare (local)");
    return;
  }

  if (tool === "save-snippet") {
    const name = parseFormulaName(formula) || "Untitled snippet";
    const snippet: SavedSnippet = {
      id: "snip-" + Date.now().toString(36),
      name,
      formula,
      savedAt: new Date().toISOString(),
      skillMeta: {
        pending: true,
        note: "Optional AI skill metadata not requested — local save only.",
      },
    };
    const all = loadSavedSnippets();
    all.unshift(snippet);
    const ok = persistSavedSnippets(all.slice(0, 40));
    recordToolInvocation(tool, "local", {
      billed: false,
      path: "storage",
      detail: ok ? "saved" : "storage-failed",
    });
    appendBubble(
      "assistant",
      ok
        ? 'Saved snippet "' + name + '" locally (Rune skills metadata optional later). Local · No AI cost.'
        : "Could not write local snippet storage — draft unchanged. Local attempt · No AI cost.",
    );
    setStatus(ok ? "Snippet saved" : "Snippet save failed");
    return;
  }

  if (tool === "enforce-standards") {
    const scored = scoreCodeStandards(formula);
    refreshCodeStandards(formula);
    if (scored.tone === "good") {
      recordToolInvocation(tool, "hybrid", {
        billed: false,
        path: "deterministic",
        detail: scored.detail,
      });
      recordHistoryChange({
        objectKey: historyObjectKeyForOpenCalc(),
        title: openCalcTitle(),
        description: "Enforced formatting standards",
        kind: "standards",
        source: "local",
        status: "modified",
        diff: "  (no expression change)\n  Standards · " + scored.detail,
        properties: [{ name: "Standards", before: "unchecked", after: scored.detail }],
        validation: { tests: "Deterministic", standards: scored.detail },
      });
      appendBubble(
        "assistant",
        "Enforce Standards — deterministic checks look good (" +
          scored.detail +
          "). No AI call. Hybrid · deterministic path.",
      );
      setStatus("Standards OK (local)");
      return;
    }
    recordToolInvocation(tool, "hybrid", {
      billed: true,
      path: "ai",
      detail: scored.detail,
    });
    lastFormulaTouchSource = "ai";
    appendBubble(
      "assistant",
      "Enforce Standards — deterministic flags: " +
        scored.detail +
        ". Asking Rune for a standards pass (hybrid → AI).",
    );
    routeFormulaToolToChat(tool, formula);
    return;
  }

  if (tool === "optimize") {
    const findings = staticOptimizeFindings(formula);
    if (findings.length) {
      recordToolInvocation(tool, "hybrid", {
        billed: false,
        path: "deterministic",
        detail: findings.join("; "),
      });
      appendBubble(
        "assistant",
        "Optimize — static findings (no AI):\n• " +
          findings.join("\n• ") +
          "\nSay if you want me to apply a rewrite, or run Optimize again for a deeper AI pass.",
      );
      setStatus("Optimize (static)");
      return;
    }
    recordToolInvocation(tool, "hybrid", { billed: true, path: "ai", detail: "no-static-findings" });
    appendBubble(
      "assistant",
      "Optimize — no static pattern hits; escalating to Rune for a deeper pass (hybrid → AI).",
    );
    routeFormulaToolToChat(tool, formula);
    return;
  }

  if (tool === "debug") {
    const issues = balanceIssues(formula);
    if (issues.length) {
      recordToolInvocation(tool, "hybrid", {
        billed: false,
        path: "deterministic",
        detail: issues.join("; "),
      });
      appendBubble(
        "assistant",
        "Debug — syntax validation (no AI):\n• " + issues.join("\n• "),
      );
      setStatus("Debug (syntax)");
      return;
    }
    recordToolInvocation(tool, "hybrid", { billed: true, path: "ai", detail: "syntax-clean" });
    appendBubble(
      "assistant",
      "Debug — syntax validation clean; asking Rune about filter context and logic (hybrid → AI).",
    );
    routeFormulaToolToChat(tool, formula);
    return;
  }

  if (tool === "comment-code" || tool === "document") {
    recordToolInvocation(tool, "ai", { billed: true, path: "ai" });
    lastFormulaTouchSource = "ai";
    recordHistoryChange({
      objectKey: historyObjectKeyForOpenCalc(),
      title: openCalcTitle(),
      description: tool === "document" ? "Requested documentation" : "Requested code comments",
      kind: "documentation",
      source: "ai",
      status: "modified",
      diff: "  (AI documentation request — apply when Rune returns a draft)",
      properties: [{ name: "Tool", before: "—", after: tool }],
      validation: { tests: "Pending AI", standards: "—" },
    });
    routeFormulaToolToChat(tool, formula);
    return;
  }
}

export function isFormulaToolId(value: string): value is FormulaToolId {
  return (
    value === "enforce-standards" ||
    value === "comment-code" ||
    value === "remove-comments" ||
    value === "optimize" ||
    value === "debug" ||
    value === "document" ||
    value === "compare" ||
    value === "save-snippet"
  );
}

export const NEW_CALC_TABLE_ALIASES: Record<string, string> = {
  "fact sales": "Fact Sales",
  "fact-sales": "Fact Sales",
  factsales: "Fact Sales",
  "dim date": "Dim Date",
  "dim-date": "Dim Date",
  dimdate: "Dim Date",
  "dim product": "Dim Product",
  "dim-product": "Dim Product",
  dimproduct: "Dim Product",
};

export const NEW_CALC_TABLE_TOKEN =
  "Fact\\s+Sales|Dim\\s+Date|Dim\\s+Product|fact-sales|dim-date|dim-product";
export const NEW_CALC_KIND_TOKEN = "measure|calculated\\s*column|calc(?:ulated)?\\s*column|column";

export function resolveNewCalcTable(raw: string): string | undefined {
  const key = raw.trim().toLowerCase().replace(/['"]/g, "");
  return NEW_CALC_TABLE_ALIASES[key];
}

export function cleanNewCalcName(value: string): string {
  return value.trim().replace(/\s+/g, " ");
}

export function refreshNewCalcAwait(): NewCalcAwait {
  if (!pendingNewCalcMeta.kind) newCalcAwait = "kind";
  else if (!pendingNewCalcMeta.name) newCalcAwait = "name";
  else if (pendingNewCalcMeta.kind === "column" && !pendingNewCalcMeta.table) newCalcAwait = "table";
  else newCalcAwait = "ready";
  return newCalcAwait;
}

export function syncNewCalcDraftFormula() {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!draft || !draftingNewCalc) return;
  const name = pendingNewCalcMeta.name || "New Measure";
  const body = draft.value.includes("=") ? draft.value.split("=").slice(1).join("=").replace(/^\s*\n?/, "") : "";
  const next = name + " =\n" + (body || "");
  setCodeDraftValue(next, true);
  updateCodeCalcTitle(pendingNewCalcMeta.name ? "[" + pendingNewCalcMeta.name + "]" : "New calculation");
}

export function parseNewCalcKind(raw: string): CodeCalcKind | undefined {
  const kindMatch =
    raw.match(new RegExp("\\b(?:kind|type)\\s*[:=]?\\s*(" + NEW_CALC_KIND_TOKEN + ")\\b", "i")) ||
    raw.match(new RegExp("^\\s*(" + NEW_CALC_KIND_TOKEN + ")\\b", "i")) ||
    raw.match(new RegExp("\\b(?:as|a)\\s+(" + NEW_CALC_KIND_TOKEN + ")\\b", "i"));
  if (!kindMatch) return undefined;
  return kindMatch[1].toLowerCase().includes("column") ? "column" : "measure";
}

export function parseNewCalcTable(raw: string): string | undefined {
  const bare = resolveNewCalcTable(raw);
  if (bare) return bare;
  const tableMatch = raw.match(
    new RegExp("\\b(?:table|on|in)\\s*[:=]?\\s*[\"']?(" + NEW_CALC_TABLE_TOKEN + ")[\"']?", "i"),
  );
  return tableMatch ? resolveNewCalcTable(tableMatch[1]) : undefined;
}

export function parseNewCalcExplicitName(raw: string): string | undefined {
  const nameStop = "(?=\\s*[\"']|\\s+(?:on|in|table)\\b|$)";
  const named = raw.match(
    new RegExp("\\b(?:named|called|name)\\b\\s*[:=]?\\s*[\"']?([A-Za-z_][\\w %]*?)" + nameStop, "i"),
  );
  if (named) return cleanNewCalcName(named[1]);
  const quoted = raw.match(/^["']([A-Za-z_][\w %]+)["']\s*$/);
  if (quoted) return cleanNewCalcName(quoted[1]);
  // kind + name [+ on table], but never treat “on …” as the name (kind+table-only replies).
  const compound = raw.match(
    new RegExp(
      "^\\s*(" +
        NEW_CALC_KIND_TOKEN +
        ")\\s+(?!on\\b|in\\b|table\\b)([A-Za-z_][\\w %]+?)(?:\\s+on\\s+(" +
        NEW_CALC_TABLE_TOKEN +
        "))?\\s*$",
      "i",
    ),
  );
  if (compound) return cleanNewCalcName(compound[2]);
  return undefined;
}

/**
 * Chip / starter prompts that must not become a New Calc bare name when
 * they flow through `sendChatMessage` (takeover, dock suggestions, AI actions).
 */
export function reservedNewCalcChatPrompts(): string[] {
  const out: string[] = [];
  for (const s of TAKEOVER_STARTERS) out.push(s.prompt);
  for (const c of CHAT_ACTION_CARDS) out.push(c.prompt);
  for (const p of CHAT_SUGGESTION_PROMPTS) out.push(p);
  for (const p of CODE_AI_ACTION_PROMPTS) out.push(p);
  out.push(MAINTENANCE_PLAN_PROMPT);
  // Live chips on the page cover HTML drift and dynamically rendered cards.
  for (const el of document.querySelectorAll(
    "[data-suggestion], [data-ai-action], [data-chat-action], [data-ask-rune]",
  )) {
    for (const attr of ["data-suggestion", "data-ai-action", "data-chat-action", "data-ask-rune"] as const) {
      const value = el.getAttribute(attr);
      if (value && value.trim()) out.push(value.trim());
    }
  }
  return out;
}

/** Reserved chat phrases that must not become a New Calc bare name. */
export function isReservedNewCalcChat(raw: string): boolean {
  const q = raw.trim().toLowerCase();
  if (!q) return true;
  if (isApplyChatIntent(q)) return true;
  if (reservedNewCalcChatPrompts().some((p) => p.toLowerCase() === q)) return true;
  // Formula toolbelt AI routes open with these fixed stems (plus the draft body).
  if (
    /^(optimize this dax|debug this formula|document this calculation|comment code|enforce contoso)\b/i.test(
      raw.trim(),
    )
  ) {
    return true;
  }
  if (/\bhighlight\b/.test(q) && /\bsum\b/.test(q)) return true;
  if ((/\brewrite\b/.test(q) || /\bchange\b/.test(q) || /\bconvert\b/.test(q)) && /\bsumx\b/.test(q)) return true;
  if (/^(?:set|put|use)\s+formula\s*(?:to|=)\s*/i.test(raw.trim())) return true;
  return false;
}

/**
 * While New Calc is open, bind kind / name / table from chat.
 * Small await state machine: bare values only fill the field we’re waiting for.
 */
export function tryBindNewCalcChat(text: string): boolean {
  if (!draftingNewCalc) return false;
  const raw = text.trim();
  if (!raw) return false;
  if (isReservedNewCalcChat(raw)) return false;

  const awaiting = refreshNewCalcAwait();
  let matched = false;

  const table = parseNewCalcTable(raw);
  if (table) {
    // Bare Contoso table, or “… on Fact Sales”, or awaiting table.
    if (resolveNewCalcTable(raw) || /\b(?:table|on|in)\b/i.test(raw) || awaiting === "table") {
      pendingNewCalcMeta.table = table;
      matched = true;
    }
  }

  const kind = parseNewCalcKind(raw);
  if (kind) {
    pendingNewCalcMeta.kind = kind;
    matched = true;
  }

  const explicitName = parseNewCalcExplicitName(raw);
  if (explicitName) {
    pendingNewCalcMeta.name = explicitName;
    matched = true;
  } else if (
    !pendingNewCalcMeta.name &&
    !resolveNewCalcTable(raw) &&
    !new RegExp("^\\s*(?:" + NEW_CALC_KIND_TOKEN + ")\\s*$", "i").test(raw)
  ) {
    // Bare name (e.g. “Sales Amount”) only when name is still missing and the whole
    // reply is not a Contoso table / kind-only line. Demo formula + starters already ran.
    const bareName = raw.match(/^([A-Za-z_][\w %]+)$/);
    if (bareName && (awaiting === "name" || awaiting === "kind")) {
      pendingNewCalcMeta.name = cleanNewCalcName(bareName[1]);
      matched = true;
    }
  }

  if (!matched) return false;

  refreshNewCalcAwait();
  if (pendingNewCalcMeta.name) syncNewCalcDraftFormula();
  if (current !== "code") switchStage("code");

  const bits: string[] = [];
  if (pendingNewCalcMeta.kind) bits.push("kind " + pendingNewCalcMeta.kind);
  if (pendingNewCalcMeta.name) bits.push("name “" + pendingNewCalcMeta.name + "”");
  if (pendingNewCalcMeta.table) bits.push("table " + pendingNewCalcMeta.table);
  const need: string[] = [];
  if (!pendingNewCalcMeta.kind) need.push("a kind");
  if (!pendingNewCalcMeta.name) need.push("a name");
  if (pendingNewCalcMeta.kind === "column" && !pendingNewCalcMeta.table) need.push("a home table");
  appendBubble(
    "assistant",
    "Got it — " +
      bits.join(", ") +
      "." +
      (need.length ? " Still need " + need.join(" and ") + " before Apply." : " Hit Apply when the formula looks right."),
  );
  setStatus(need.length ? "New calc — still need " + need.join(" / ") : "New calc details set");
  setPose("casting");
  return true;
}

export function calcDisplayName(calc: CodeCalc): string {
  if (calc.kind === "measure") return "[" + calc.name + "]";
  return "'" + (calc.table || "Table") + "'[" + calc.name + "]";
}

export function updateCodeCalcTitle(text: string) {
  const title = $("code-calc-title");
  if (title) title.textContent = text;
}

export function updateCodeCalcKind(kind?: CodeCalcKind | null) {
  const badge = $("code-calc-kind");
  if (!badge) return;
  if (!kind) {
    badge.textContent = "Draft";
    return;
  }
  badge.textContent = kind === "measure" ? "Measure" : "Column";
}

export type CalcContextStub = {
  table: string;
  dtype: string;
  format: string;
  usedBy: number;
  dependsOn: number;
  similar: number;
};

export const CALC_CONTEXT_STUBS: Record<string, CalcContextStub> = {
  "sales-amount": {
    table: "Fact Sales",
    dtype: "Decimal number",
    format: "Currency ($)",
    usedBy: 5,
    dependsOn: 0,
    similar: 2,
  },
  "cost-amount": {
    table: "Fact Sales",
    dtype: "Decimal number",
    format: "Currency ($)",
    usedBy: 3,
    dependsOn: 0,
    similar: 2,
  },
  "margin-pct": {
    table: "Fact Sales",
    dtype: "Decimal number",
    format: "Percentage",
    usedBy: 2,
    dependsOn: 2,
    similar: 1,
  },
  "order-count": {
    table: "Fact Sales",
    dtype: "Whole number",
    format: "General",
    usedBy: 4,
    dependsOn: 0,
    similar: 1,
  },
  "fact-margin": {
    table: "Fact Sales",
    dtype: "Decimal number",
    format: "Currency ($)",
    usedBy: 1,
    dependsOn: 2,
    similar: 2,
  },
  "dim-date-year": {
    table: "Dim Date",
    dtype: "Whole number",
    format: "General",
    usedBy: 6,
    dependsOn: 1,
    similar: 0,
  },
  "dim-product-brand": {
    table: "Dim Product",
    dtype: "Text",
    format: "General",
    usedBy: 3,
    dependsOn: 1,
    similar: 0,
  },
};

export function renderCalcContext(calc: CodeCalc | null) {
  const stub =
    (calc && CALC_CONTEXT_STUBS[calc.id]) ||
    (calc
      ? {
          table: calc.table || (calc.kind === "measure" ? "Model" : "—"),
          dtype: calc.kind === "measure" ? "Decimal number" : "Text",
          format: "General",
          usedBy: 0,
          dependsOn: 0,
          similar: 0,
        }
      : {
          table: "—",
          dtype: "—",
          format: "—",
          usedBy: 0,
          dependsOn: 0,
          similar: 0,
        });
  const set = (id: string, value: string) => {
    const el = $(id);
    if (el) el.textContent = value;
  };
  set("ctx-table", stub.table);
  set("ctx-dtype", stub.dtype);
  set("ctx-format", stub.format);
  set("ctx-used-by", String(stub.usedBy));
  set("ctx-depends-on", String(stub.dependsOn));
  set("ctx-similar", String(stub.similar));
  set("ctx-related-count", "(" + String(3) + ")");
}

export type InspectorTab =
  | "results"
  | "deps"
  | "perf"
  | "standards"
  | "tests"
  | "docs"
  | "history";

export const INSPECTOR_TABS: InspectorTab[] = [
  "results",
  "deps",
  "perf",
  "standards",
  "tests",
  "docs",
  "history",
];

export function selectInspectorTab(tab: InspectorTab) {
  document.querySelectorAll<HTMLButtonElement>("[data-inspector-tab]").forEach((btn) => {
    const id = btn.getAttribute("data-inspector-tab") || "";
    btn.setAttribute("aria-selected", id === tab ? "true" : "false");
  });
  for (const id of INSPECTOR_TABS) {
    const panel = $("inspector-panel-" + id);
    if (panel) panel.hidden = id !== tab;
  }
  if (tab === "history") renderCodeInspectHistory();
}

/* ---- History stage + Code inspect History (live ledger + Contoso seed) --- */
export let historySourceFilter: SourceFilter = "all";
export let historySearchQuery = "";
export let selectedHistoryChangeId: string | null = null;
export let historyInspectorTab: "changes" | "impact" | "validation" | "details" = "changes";
export let codeHistObjectKey = "measure:sales-amount";
/** Last AI/local touch on the formula — colors Apply source when chat/tools drove the draft. */
export let lastFormulaTouchSource: "manual" | "ai" | "local" = "manual";

export function historyObjectKeyForOpenCalc(): string {
  const calc = activeCodeCalcs().find((c) => c.id === openCodeCalcId);
  return historyObjectKeyForCalc(calc || null);
}

export function openCalcTitle(): string {
  const calc = activeCodeCalcs().find((c) => c.id === openCodeCalcId);
  return calc ? calc.name : "Formula draft";
}

export function recordCodePropertyHistory(opts: {
  title: string;
  description: string;
  kind: HistoryRecordInput["kind"];
  source: HistoryRecordInput["source"];
  before: string;
  after: string;
}) {
  recordHistoryChange({
    objectKey: historyObjectKeyForOpenCalc(),
    title: opts.title,
    description: opts.description,
    kind: opts.kind,
    source: opts.source,
    status: "modified",
    diff: buildExpressionDiff(opts.before, opts.after),
    properties: [{ name: "Expression", before: opts.before.slice(0, 80), after: opts.after.slice(0, 80) }],
    validation: { tests: "Not run offline", standards: "—" },
  });
}

export function installHistoryPersistBridge() {
  setHistoryPersistBridge({
    load: async (fileKey) => {
      const api = (window as any).pywebview && (window as any).pywebview.api;
      if (api && typeof api.history_load === "function") {
        const result = await Promise.resolve(api.history_load(fileKey));
        if (result && result.ok && Array.isArray(result.changes)) {
          return result.changes as HistoryChange[];
        }
        return [];
      }
      return null;
    },
    save: async (fileKey, changes) => {
      const api = (window as any).pywebview && (window as any).pywebview.api;
      if (api && typeof api.history_save === "function") {
        const result = await Promise.resolve(api.history_save(fileKey, changes));
        return !!(result && result.ok);
      }
      return false;
    },
  });
}

export async function undoViaBridge(changeId: string, forceDrift = false): Promise<Record<string, unknown>> {
  const api = (window as any).pywebview && (window as any).pywebview.api;
  if (!api || typeof api.undo !== "function") {
    return { ok: false, reason: "undo bridge not available" };
  }
  const result = await Promise.resolve(api.undo(changeId, forceDrift));
  if (result && result.ok) {
    const prior = findChange(changeId);
    recordHistoryChange({
      objectKey: prior?.objectKey || "restore:" + changeId,
      title: prior?.title || changeId,
      description: "Previous version restored",
      kind: "restore",
      source: "restore",
      status: "modified",
      diff: prior?.changes.diff || `↺ restored ${changeId}`,
      properties: [{ name: "Restored change", before: changeId, after: "reverted" }],
      detailsExtra: { restoredChangeId: changeId },
      validation: { tests: "Undo bridge", standards: "—" },
    });
  }
  return result && typeof result === "object" ? result : { ok: false, reason: "unexpected undo result" };
}

export function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function renderInspectorPayload(
  change: HistoryChange,
  tab: "changes" | "impact" | "validation" | "details",
): string {
  if (tab === "changes") {
    const rows = change.changes.properties
      .map(
        (p) =>
          `<tr><td>${escapeHtml(p.name)}</td><td>${escapeHtml(p.before)}</td><td>${escapeHtml(p.after)}</td></tr>`,
      )
      .join("");
    return (
      `<pre class="history-diff">${escapeHtml(change.changes.diff)}</pre>` +
      `<table class="history-prop-table"><thead><tr><th>Property</th><th>Before</th><th>After</th></tr></thead><tbody>${rows}</tbody></table>`
    );
  }
  if (tab === "impact") {
    const dep = change.impact.dependsOn.map((x) => `<li>${escapeHtml(x)}</li>`).join("") || "<li class='muted'>None</li>";
    const aff = change.impact.affected.map((x) => `<li>${escapeHtml(x)}</li>`).join("") || "<li class='muted'>None recorded</li>";
    return `<p><strong>Depends on</strong></p><ul>${dep}</ul><p><strong>Affected</strong></p><ul>${aff}</ul>`;
  }
  if (tab === "validation") {
    return (
      `<p><strong>Previous result</strong> · ${escapeHtml(change.validation.previousResult || "—")}</p>` +
      `<p><strong>Current result</strong> · ${escapeHtml(change.validation.currentResult || "—")}</p>` +
      `<p><strong>Tests</strong> · ${escapeHtml(change.validation.tests)}</p>` +
      `<p><strong>Standards</strong> · ${escapeHtml(change.validation.standards)}</p>`
    );
  }
  const extras = Object.entries(change.detailsExtra)
    .map(([k, v]) => `<div><dt>${escapeHtml(k)}</dt><dd>${escapeHtml(v)}</dd></div>`)
    .join("");
  return (
    `<dl class="code-calc-context-grid">` +
    `<div><dt>Timestamp</dt><dd>${escapeHtml(formatHistoryShortDate(change.at) + " · " + formatHistoryTime(change.at))}</dd></div>` +
    `<div><dt>Author</dt><dd>${escapeHtml(change.author)}</dd></div>` +
    `<div><dt>Source</dt><dd>${escapeHtml(change.sourceLabel)}</dd></div>` +
    `<div><dt>Description</dt><dd>${escapeHtml(change.description)}</dd></div>` +
    extras +
    `</dl>`
  );
}

export function renderHistoryLog() {
  const list = $("history-log-list");
  const empty = $("history-log-empty");
  if (!list) return;
  const filtered = filterChanges(historySearchQuery, historySourceFilter);
  if (empty) empty.hidden = filtered.length > 0;
  if (!filtered.length) {
    list.innerHTML = "";
    return;
  }
  const groups = groupChangesByDay(filtered);
  list.innerHTML = groups
    .map((g) => {
      const cards = g.items
        .map((c) => {
          const selected = c.id === selectedHistoryChangeId ? " is-selected" : "";
          const st =
            c.status === "created" ? " is-created" : c.status === "deleted" ? " is-deleted" : "";
          return (
            `<button type="button" class="history-card${selected}" data-history-id="${escapeHtml(c.id)}">` +
            `<span class="history-card-icon" aria-hidden="true">${kindGlyph(c.kind)}</span>` +
            `<span class="history-card-body">` +
            `<span class="history-card-title">${escapeHtml(c.title)}</span>` +
            `<span class="history-card-desc">${escapeHtml(c.description)}</span>` +
            `<span class="history-card-meta">v${c.version} · ${escapeHtml(c.sourceLabel)}</span>` +
            `</span>` +
            `<span class="history-card-aside">` +
            `<span class="history-card-time">${escapeHtml(formatHistoryTime(c.at))}</span>` +
            `<span class="history-card-status${st}">${escapeHtml(statusLabel(c.status))}</span>` +
            `</span></button>`
          );
        })
        .join("");
      return `<section class="history-day"><h3 class="history-day-label">${escapeHtml(g.label)}</h3>${cards}</section>`;
    })
    .join("");
}

export function renderHistoryVersions(objectKey: string, title: string) {
  const wrap = $("history-versions");
  const list = $("history-versions-list");
  const titleEl = $("history-versions-title");
  const sub = $("history-versions-sub");
  const versions = versionsForObject(objectKey);
  if (!wrap || !list) return;
  if (!versions.length) {
    wrap.hidden = true;
    return;
  }
  wrap.hidden = false;
  if (titleEl) titleEl.textContent = title;
  if (sub) sub.textContent = `Version history · ${versions.length} revisions`;
  list.innerHTML = versions
    .map((v) => {
      const cls =
        (v.current ? " is-current" : "") + (v.checkpoint ? " is-checkpoint" : "");
      const badge = v.current ? `<span class="history-current-badge">Current</span>` : "";
      return (
        `<li class="history-version-item${cls}">` +
        `<span class="history-version-node" aria-hidden="true"></span>` +
        `<div class="history-version-title">v${v.version} — ${escapeHtml(v.title)}${badge}</div>` +
        `<p class="history-version-meta">${escapeHtml(formatHistoryShortDate(v.at))} · ${escapeHtml(v.sourceLabel)} · ${escapeHtml(v.kindLabel)}</p>` +
        `</li>`
      );
    })
    .join("");
}

export function selectHistoryChange(id: string | null) {
  selectedHistoryChangeId = id;
  const empty = $("history-side-empty");
  const inspector = $("history-inspector");
  const change = id ? findChange(id) : undefined;
  if (!change) {
    if (empty) empty.hidden = false;
    if (inspector) inspector.hidden = true;
    $("history-versions") && (($("history-versions") as HTMLElement).hidden = true);
    renderHistoryLog();
    return;
  }
  if (empty) empty.hidden = true;
  if (inspector) inspector.hidden = false;
  const title = $("history-inspector-title");
  const sub = $("history-inspector-sub");
  if (title) title.textContent = change.title;
  if (sub) {
    sub.textContent = `v${change.version} · ${change.sourceLabel} · ${statusLabel(change.status)}`;
  }
  selectHistoryInspectorTab(historyInspectorTab);
  renderHistoryVersions(change.objectKey, change.title);
  renderHistoryLog();
}

export function selectHistoryInspectorTab(tab: "changes" | "impact" | "validation" | "details") {
  historyInspectorTab = tab;
  document.querySelectorAll<HTMLButtonElement>("[data-hist-tab]").forEach((btn) => {
    const id = btn.getAttribute("data-hist-tab");
    btn.setAttribute("aria-selected", id === tab ? "true" : "false");
  });
  for (const id of ["changes", "impact", "validation", "details"] as const) {
    const panel = $("hist-panel-" + id);
    if (!panel) continue;
    panel.hidden = id !== tab;
    if (id === tab && selectedHistoryChangeId) {
      const change = findChange(selectedHistoryChangeId);
      panel.innerHTML = change ? renderInspectorPayload(change, tab) : "";
    }
  }
}

/** Deep-link from Code inspect History into the full History stage. */
export function openHistoryStageForChange(changeId: string | null) {
  const fallback =
    changesForObject(codeHistObjectKey)[0]?.id || DEMO_HISTORY_CHANGES[0]?.id || null;
  const id = changeId && findChange(changeId) ? changeId : fallback;
  if (id) selectHistoryChange(id);
  if (takeover) exitTakeover();
  switchStage("history");
  setStatus(id ? `History · ${id}` : "Stage: History");
  return id;
}

export function renderCodeInspectHistory() {
  const list = $("inspect-history-list");
  const lead = $("inspect-history-lead");
  if (!list) return;
  const versions = versionsForObject(codeHistObjectKey);
  if (lead) {
    const seedNote = isShowingHistorySeed() ? " · Contoso seed" : " · live ledger";
    lead.textContent =
      openCalcTitle() +
      " · versions preview · open a revision in the History stage" +
      seedNote;
  }
  list.innerHTML = versions
    .map((v) => {
      const changeId = v.changeId || "";
      const openId = changeId || changesForObject(codeHistObjectKey)[0]?.id || "";
      const badge = v.current
        ? `<span class="history-current-badge">Current</span>`
        : v.checkpoint
          ? `<span class="inspect-history-chip">Checkpoint</span>`
          : "";
      return (
        `<li class="inspect-history-item">` +
        `<div class="inspect-history-node" aria-hidden="true"></div>` +
        `<div class="inspect-history-body">` +
        `<strong>v${v.version} — ${escapeHtml(v.title)}${badge}</strong>` +
        `<p class="muted">${escapeHtml(formatHistoryShortDate(v.at))} · ${escapeHtml(v.sourceLabel)} · ${escapeHtml(v.kindLabel)}</p>` +
        `<button type="button" class="inspect-history-open-row" data-open-history="${escapeHtml(openId)}">Open in History</button>` +
        `</div></li>`
      );
    })
    .join("");
}

export function refreshHistoryViews() {
  const ledger = getLedgerChanges();
  if (
    selectedHistoryChangeId &&
    !ledger.some((c) => c.id === selectedHistoryChangeId)
  ) {
    selectedHistoryChangeId = ledger[0]?.id || null;
  }
  if (!selectedHistoryChangeId && ledger[0]) {
    selectedHistoryChangeId = ledger[0].id;
  }
  selectHistoryChange(selectedHistoryChangeId);
  renderCodeInspectHistory();
}

export async function loadHistoryForConnectedFile(fileKey?: string | null) {
  const key = (fileKey || selectedProjectId || "default").trim() || "default";
  codeHistObjectKey = codeHistObjectKey || "measure:sales-amount";
  await loadHistoryForFile(key);
  refreshHistoryViews();
}

export function resetHistoryStageUi() {
  historySearchQuery = "";
  historySourceFilter = "all";
  historyInspectorTab = "changes";
  const search = $("history-search") as HTMLInputElement | null;
  if (search) search.value = "";
  document.querySelectorAll<HTMLButtonElement>("[data-history-filter]").forEach((btn) => {
    const id = (btn.getAttribute("data-history-filter") || "all") as SourceFilter;
    const on = id === historySourceFilter;
    btn.classList.toggle("is-active", on);
    btn.setAttribute("aria-pressed", on ? "true" : "false");
  });
  void loadHistoryForConnectedFile(selectedProjectId);
}

export function wireHistoryStage() {
  installHistoryPersistBridge();
  onHistoryLedgerChange(() => refreshHistoryViews());
  resetHistoryStageUi();

  $("history-search")?.addEventListener("input", (e) => {
    historySearchQuery = (e.target as HTMLInputElement).value;
    renderHistoryLog();
  });

  document.querySelectorAll<HTMLButtonElement>("[data-history-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = (btn.getAttribute("data-history-filter") || "all") as SourceFilter;
      historySourceFilter = id;
      document.querySelectorAll<HTMLButtonElement>("[data-history-filter]").forEach((b) => {
        const match = b.getAttribute("data-history-filter") === id;
        b.classList.toggle("is-active", match);
        b.setAttribute("aria-pressed", match ? "true" : "false");
      });
      renderHistoryLog();
    });
  });

  $("history-log-list")?.addEventListener("click", (e) => {
    const card = (e.target as HTMLElement | null)?.closest("[data-history-id]") as HTMLElement | null;
    const id = card?.getAttribute("data-history-id");
    if (id) selectHistoryChange(id);
  });

  document.querySelectorAll<HTMLButtonElement>("[data-hist-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.getAttribute("data-hist-tab");
      if (tab === "changes" || tab === "impact" || tab === "validation" || tab === "details") {
        selectHistoryInspectorTab(tab);
      }
    });
  });

  $("history-export")?.addEventListener("click", () => {
    setStatus("Export stub — Contoso change log stays local");
  });
  $("history-filter-more")?.addEventListener("click", () => {
    setStatus("More filters stub — use All / Manual / AI / Local chips");
  });

  $("inspect-history-list")?.addEventListener("click", (e) => {
    const btn = (e.target as HTMLElement | null)?.closest(
      "[data-open-history]",
    ) as HTMLButtonElement | null;
    if (!btn) return;
    const id = btn.getAttribute("data-open-history") || "";
    openHistoryStageForChange(id || null);
  });
}

export type InspectDocs = { business: string; technical: string; usage: string };

export const CALC_DOCS_STUBS: Record<string, InspectDocs> = {
  "sales-amount": {
    business: "Total recognized sales across the applicable filter context.",
    technical: "Aggregates the Amount column from the Fact Sales table using SUM.",
    usage:
      "Respects active relationships and report filter context. Returns blank when no applicable rows exist.",
  },
  "cost-amount": {
    business: "Total product cost for sales in the active filter context.",
    technical: "SUM of 'Fact Sales'[Cost].",
    usage: "Pair with Sales Amount for margin analysis; blank when no rows match.",
  },
  "margin-pct": {
    business: "Gross margin as a share of sales.",
    technical: "DIVIDE ( [Sales Amount] - [Cost Amount], [Sales Amount] ).",
    usage: "Prefer DIVIDE over / so divide-by-zero stays blank.",
  },
};

export const DEFAULT_DOCS: InspectDocs = {
  business: "Stub business meaning for the open calculation.",
  technical: "Stub technical definition derived from the formula box.",
  usage: "Stub usage notes — Contoso demo only.",
};

export function renderInspectDocs(calc: CodeCalc | null) {
  const docs = (calc && CALC_DOCS_STUBS[calc.id]) || DEFAULT_DOCS;
  const set = (id: string, value: string) => {
    const el = $(id);
    if (el) el.textContent = value;
  };
  set("docs-business", docs.business);
  set("docs-technical", docs.technical);
  set("docs-usage", docs.usage);
}

export function parseCurrencyStub(text: string): number | null {
  const cleaned = text.replace(/·.*$/, "").replace(/[^0-9.-]/g, "");
  if (!cleaned) return null;
  const n = Number(cleaned);
  return Number.isFinite(n) ? n : null;
}

export function formatCurrencyDelta(prev: number, curr: number): string {
  const delta = curr - prev;
  const pct = prev === 0 ? 0 : (delta / prev) * 100;
  const sign = delta >= 0 ? "+" : "−";
  const abs = Math.abs(delta).toLocaleString("en-US");
  return sign + "$" + abs + " (" + sign + Math.abs(pct).toFixed(2) + "%)";
}

export function renderInspectResultMeta(gated: boolean) {
  const delta = $("code-result-delta");
  const timing = $("code-result-timing");
  const filter = $("code-result-filter");
  if (filter) filter.textContent = "Filter context: All dates · All products";
  if (gated) {
    if (delta) {
      delta.hidden = true;
      delta.textContent = "";
    }
    if (timing) timing.textContent = "—";
    return;
  }
  const prevText = $("code-result-prev")?.textContent || "";
  const currText = $("code-result-curr")?.textContent || "";
  const prev = parseCurrencyStub(prevText);
  const curr = parseCurrencyStub(currText);
  if (delta) {
    if (prev != null && curr != null && prev !== curr) {
      delta.hidden = false;
      delta.textContent = formatCurrencyDelta(prev, curr);
      delta.classList.toggle("is-down", curr < prev);
    } else if (prev != null && curr != null) {
      delta.hidden = false;
      delta.textContent = "$0 (0.00%)";
      delta.classList.remove("is-down");
    } else {
      delta.hidden = true;
      delta.textContent = "";
    }
  }
  if (timing) timing.textContent = "42 ms";
}

export function copyCurrentResult() {
  const curr = $("code-result-curr");
  const text = curr ? curr.textContent || "" : "";
  if (!text) return;
  const nav = navigator as any;
  if (nav.clipboard && typeof nav.clipboard.writeText === "function") {
    nav.clipboard.writeText(text).then(
      () => setStatus("Copied current result"),
      () => setStatus("Copy failed"),
    );
  } else {
    setStatus("Clipboard unavailable — select the result and copy");
  }
}

export function copyCodeDraft() {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!draft) return;
  const text = draft.value;
  const nav = navigator as any;
  if (nav.clipboard && typeof nav.clipboard.writeText === "function") {
    nav.clipboard.writeText(text).then(
      () => setStatus("Copied formula"),
      () => setStatus("Copy failed — select and copy manually"),
    );
  } else {
    draft.select();
    setStatus("Select and copy (clipboard API unavailable on file://)");
  }
}

export function syncCodeHistoryButtons() {
  const undo = $("code-undo") as HTMLButtonElement | null;
  const redo = $("code-redo") as HTMLButtonElement | null;
  if (undo) undo.disabled = codeHistoryIndex <= 0;
  if (redo) redo.disabled = codeHistoryIndex < 0 || codeHistoryIndex >= codeHistory.length - 1;
}

export function setCodeDraftValue(value: string, recordHistory: boolean) {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!draft) return;
  codeHistoryQuiet = true;
  draft.value = value;
  codeHistoryQuiet = false;
  if (recordHistory) pushCodeHistory(value);
  refreshCodeStandards(value);
  syncCodeHistoryButtons();
}

/** Public: Rune / shell inject or replace the formula editor text (undo-coherent). */
export function setCodeDraft(value: string, opts?: { selectAll?: boolean; focus?: boolean }) {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!draft) return false;
  if (current !== "code") switchStage("code");
  setCodeDraftValue(String(value ?? ""), true);
  if (opts?.focus !== false) draft.focus();
  if (opts?.selectAll) {
    draft.setSelectionRange(0, draft.value.length);
  } else {
    const end = draft.value.length;
    draft.setSelectionRange(end, end);
  }
  flashCodeDraft();
  return true;
}

export function getCodeDraft(): string {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  return draft ? draft.value : "";
}

export function flashCodeDraft() {
  const pane = document.querySelector(".code-editor-pane");
  if (!pane) return;
  pane.classList.remove("is-rune-flash");
  void (pane as HTMLElement).offsetWidth;
  pane.classList.add("is-rune-flash");
}

/** Public: select/highlight a character range in the formula box. */
export function selectCodeRange(start: number, end?: number) {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!draft) return false;
  if (current !== "code") switchStage("code");
  const len = draft.value.length;
  const a = Math.max(0, Math.min(len, Math.floor(start)));
  const b = Math.max(a, Math.min(len, Math.floor(end == null ? a : end)));
  draft.focus();
  draft.setSelectionRange(a, b);
  flashCodeDraft();
  return true;
}

/** Public: find needle (case-insensitive) and select first match. */
export function highlightCodeText(needle: string) {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!draft || !needle) return false;
  const hay = draft.value;
  const idx = hay.toLowerCase().indexOf(String(needle).toLowerCase());
  if (idx < 0) return false;
  return selectCodeRange(idx, idx + needle.length);
}

export function rewriteSalesAmountToSumx(formula: string): string | null {
  const next = formula.replace(
    /SUM\s*\(\s*('Fact Sales')\s*\[\s*Amount\s*\]\s*\)/i,
    "SUMX ( $1, $1[Amount] )",
  );
  if (next === formula) {
    const loose = formula.replace(/SUM\s*\(/i, "SUMX ( ");
    return loose === formula ? null : loose;
  }
  return next;
}

export function pushCodeHistory(value: string) {
  if (codeHistoryIndex >= 0 && codeHistory[codeHistoryIndex] === value) {
    syncCodeHistoryButtons();
    return;
  }
  codeHistory = codeHistory.slice(0, codeHistoryIndex + 1);
  codeHistory.push(value);
  if (codeHistory.length > 40) {
    codeHistory = codeHistory.slice(codeHistory.length - 40);
  }
  codeHistoryIndex = codeHistory.length - 1;
  syncCodeHistoryButtons();
}

export function undoCodeDraft() {
  if (codeHistoryIndex <= 0) return;
  codeHistoryIndex -= 1;
  setCodeDraftValue(codeHistory[codeHistoryIndex], false);
  setStatus("Undo");
}

export function redoCodeDraft() {
  if (codeHistoryIndex >= codeHistory.length - 1) return;
  codeHistoryIndex += 1;
  setCodeDraftValue(codeHistory[codeHistoryIndex], false);
  setStatus("Redo");
}

/** Demo Contoso Standards score for the open formula. */
export function scoreCodeStandards(formula: string): { tone: StandardsTone; detail: string } {
  const text = formula.trim();
  if (!text) return { tone: "bad", detail: "Empty formula" };
  let score = 0;
  const notes: string[] = [];
  if (/=/.test(text)) {
    score += 1;
  } else {
    notes.push("missing name =");
  }
  if (/'[A-Za-z][^']*'\[[^\]]+\]/.test(text) || /\[[^\]]+\]/.test(text)) {
    score += 1;
  } else {
    notes.push("no field refs");
  }
  if (/\//.test(text) && !/DIVIDE\s*\(/i.test(text)) {
    score -= 1;
    notes.push("prefer DIVIDE");
  }
  if (/DIVIDE\s*\(/i.test(text) || /SUM(?:X)?\s*\(/i.test(text) || /DISTINCTCOUNT\s*\(/i.test(text)) {
    score += 1;
  }
  if (/\bEVALUATE\b/i.test(text) || /\bDEFINE\b/i.test(text)) {
    score -= 2;
    notes.push("query script in measure box");
  }
  if (score >= 2) return { tone: "good", detail: notes[0] || "follows Contoso Code standards" };
  if (score >= 0) return { tone: "warning", detail: notes[0] || "review against Standards" };
  return { tone: "bad", detail: notes[0] || "fails Contoso Code standards" };
}

export function refreshCodeStandards(formula?: string) {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  const badge = $("code-standards");
  if (!badge) return;
  const scored = scoreCodeStandards(formula ?? draft?.value ?? "");
  badge.classList.remove("is-good", "is-warning", "is-bad");
  badge.classList.add("is-" + scored.tone);
  const label = "Standards: " + scored.tone + " — " + scored.detail;
  badge.title = label;
  badge.setAttribute("aria-label", label);
}

export function updateCodeResultStubs(calcId: string | null) {
  const stub = (calcId && CODE_RESULT_STUBS[calcId]) || { prev: "—", curr: "—" };
  const prev = $("code-result-prev");
  if (prev) prev.textContent = stub.prev;
  renderCurrentResult();
}

/** Current Result needs model data — refuse to fake it without Full data access. */
export function renderCurrentResult() {
  const curr = $("code-result-curr");
  const hint = $("code-result-curr-hint");
  if (!curr) return;
  if (!runePermissions.fullDataAccess) {
    curr.textContent = FULL_DATA_REQUIRED_MSG;
    curr.classList.add("is-gated");
    if (hint) {
      hint.hidden = false;
      hint.textContent = "Needs Full data access to evaluate";
    }
    renderInspectResultMeta(true);
    return;
  }
  const stub = (openCodeCalcId && CODE_RESULT_STUBS[openCodeCalcId]) || null;
  // Demo: show a slightly higher current than previous when both are currency stubs.
  let shown = stub ? stub.curr : "—";
  if (stub && stub.prev === "$1,248,310" && !/·/.test(stub.curr)) {
    shown = "$1,250,245";
  }
  curr.textContent = shown;
  curr.classList.remove("is-gated");
  if (hint) {
    hint.hidden = true;
    hint.textContent = "";
  }
  renderInspectResultMeta(false);
}

/** Demo: refresh Current Result only — never runs on formula edit. */
export function refreshCurrentResult() {
  const curr = $("code-result-curr");
  const btn = $("code-result-refresh");
  if (!curr) return;
  if (!runePermissions.fullDataAccess) {
    renderCurrentResult();
    if (btn) {
      btn.classList.remove("is-spinning");
      void (btn as HTMLElement).offsetWidth;
      btn.classList.add("is-spinning");
    }
    setStatus("Full data access required for Current Result");
    setPose("idle");
    return;
  }
  const base =
    (openCodeCalcId && CODE_RESULT_STUBS[openCodeCalcId]?.curr) ||
    curr.textContent ||
    "—";
  // Tiny stub jitter so a click is visibly different without implying live eval.
  const stamp = new Date().toLocaleTimeString("en-US", {
    hour12: false,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
  const next = base === "—" ? "—" : base.replace(/\s*·\s*\d{2}:\d{2}:\d{2}$/, "") + " · " + stamp;
  if (openCodeCalcId && CODE_RESULT_STUBS[openCodeCalcId]) {
    CODE_RESULT_STUBS[openCodeCalcId].curr = next;
  }
  renderCurrentResult();
  if (btn) {
    btn.classList.remove("is-spinning");
    void (btn as HTMLElement).offsetWidth;
    btn.classList.add("is-spinning");
  }
  setStatus("Current result refreshed");
}

export function insertAtCursor(textarea: HTMLTextAreaElement, text: string) {
  const start = textarea.selectionStart ?? textarea.value.length;
  const end = textarea.selectionEnd ?? start;
  const before = textarea.value.slice(0, start);
  const after = textarea.value.slice(end);
  textarea.value = before + text + after;
  const next = start + text.length;
  textarea.focus();
  textarea.setSelectionRange(next, next);
}

export function markOpenCalcRow(id: string | null) {
  document.querySelectorAll<HTMLElement>(".code-calc-item[data-calc]").forEach((row) => {
    row.classList.toggle("is-open", !!id && row.getAttribute("data-calc") === id);
  });
}

export function openCodeCalc(id: string) {
  const calc = activeCodeCalcs().find((c) => c.id === id);
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!calc || !draft) return;
  draftingNewCalc = false;
  pendingNewCalcMeta = {};
  newCalcAwait = "ready";
  openCodeCalcId = id;
  codeHistObjectKey = historyObjectKeyForOpenCalc();
  setCodeDraftValue(calc.formula, true);
  captureCompareBaseline(calc.formula);
  updateCodeCalcTitle(calcDisplayName(calc));
  updateCodeCalcKind(calc.kind);
  renderCalcContext(calc);
  renderInspectDocs(calc);
  renderCodeInspectHistory();
  draft.focus();
  draft.setSelectionRange(draft.value.length, draft.value.length);
  markOpenCalcRow(id);
  updateCodeResultStubs(id);
  setStatus("Opened " + calc.name);
}

export function refCodeCalc(id: string) {
  const calc = activeCodeCalcs().find((c) => c.id === id);
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!calc || !draft) return;
  insertAtCursor(draft, calc.ref);
  pushCodeHistory(draft.value);
  refreshCodeStandards(draft.value);
  setStatus("Inserted " + calc.ref);
}

export function parseFormulaName(formula: string): string | null {
  const first = (formula.split(/\r?\n/)[0] || "").trim();
  const m = first.match(/^([A-Za-z_][\w %]*)\s*=/);
  return m ? m[1].trim() : null;
}

export function startNewCalc() {
  draftingNewCalc = true;
  pendingNewCalcMeta = {};
  newCalcAwait = "kind";
  openCodeCalcId = null;
  codeHistObjectKey = historyObjectKeyForOpenCalc();
  markOpenCalcRow(null);
  updateCodeCalcTitle("New calculation");
  updateCodeCalcKind(null);
  renderCalcContext(null);
  renderInspectDocs(null);
  renderCodeInspectHistory();
  setCodeDraftValue("New Measure =\n", true);
  updateCodeResultStubs(null);
  appendBubble(
    "assistant",
    "New calc — tell me the kind (measure or calculated column), the name, and for a column which table it lives on (Fact Sales, Dim Date, or Dim Product). Once that’s set, hit Apply and I’ll bind the formula.",
  );
  setStatus("New calc — awaiting kind");
}

export function applyCodeCalc(): boolean {
  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (!draft) return false;
  if (!assertDemoWrite("Apply")) return false;
  const formula = draft.value;

  if (draftingNewCalc || !openCodeCalcId) {
    const name = pendingNewCalcMeta.name || parseFormulaName(formula);
    if (!name || /^new measure$/i.test(name)) {
      appendBubble(
        "assistant",
        "I still need a real name (and kind / table if it’s a column) before Apply can create this. Reply in chat, then Apply again.",
      );
      setStatus("New calc needs name from Rune chat");
      return false;
    }
    const tableMatch = formula.match(/'([^']+)'\[/);
    const kind: CodeCalcKind =
      pendingNewCalcMeta.kind ||
      (tableMatch && /\[Amount\]|\[Cost\]|\[Date\]|\[BrandName\]/.test(formula) ? "column" : "measure");
    const table =
      kind === "column" ? pendingNewCalcMeta.table || tableMatch?.[1] : pendingNewCalcMeta.table;
    if (kind === "column" && !table) {
      appendBubble(
        "assistant",
        "Calculated columns need a home table — reply with Fact Sales, Dim Date, or Dim Product, then Apply again.",
      );
      setStatus("New calc needs home table");
      return false;
    }
    // Keep the formula first line on the bound name.
    const body = formula.includes("=") ? formula.split("=").slice(1).join("=").replace(/^\s*\n?/, "") : formula;
    const boundFormula = name + " =\n" + body;
    codeNewCalcSerial += 1;
    const id = "new-calc-" + codeNewCalcSerial;
    const calc: CodeCalc = {
      id,
      kind,
      name,
      table: kind === "column" ? table : undefined,
      formula: boundFormula,
      ref: kind === "measure" ? "[" + name + "]" : "'" + (table || "Fact Sales") + "'[" + name + "]",
    };
    activeCodeCalcs().push(calc);
    CODE_RESULT_STUBS[id] = { prev: "—", curr: "—" };
    draftingNewCalc = false;
    pendingNewCalcMeta = {};
    newCalcAwait = "ready";
    renderCodeCalcs();
    openCodeCalc(id);
    const projectName = openProjects.find((p) => p.id === selectedProjectId)?.name || "session";
    const applySource = lastFormulaTouchSource === "ai" ? "ai" : "manual";
    recordHistoryChange({
      objectKey: (calc.kind === "column" ? "column:" : "measure:") + calc.id,
      title: calc.name,
      description: "Created calculation",
      kind: calc.kind === "column" ? "column" : "measure",
      source: applySource,
      status: "created",
      diff: boundFormula
        .split("\n")
        .map((line) => "+ " + line)
        .join("\n"),
      properties: [
        { name: "Kind", before: "—", after: calc.kind },
        { name: "Table", before: "—", after: calc.table || "—" },
      ],
      validation: { tests: "No tests bound", standards: "New calc · review pending" },
    });
    lastFormulaTouchSource = "manual";
    appendBubble("assistant", "Applied — created " + calcDisplayName(calc) + " in " + projectName + ".");
    setStatus("Applied new calc");
    return true;
  }

  const calc = activeCodeCalcs().find((c) => c.id === openCodeCalcId);
  if (!calc) return false;
  const beforeFormula = calc.formula;
  calc.formula = formula;
  const named = parseFormulaName(formula);
  if (named) calc.name = named;
  calc.ref = calc.kind === "measure" ? "[" + calc.name + "]" : "'" + (calc.table || "Table") + "'[" + calc.name + "]";
  captureCompareBaseline(formula);
  updateCodeCalcTitle(calcDisplayName(calc));
  updateCodeCalcKind(calc.kind);
  renderCalcContext(calc);
  renderCodeCalcs();
  markOpenCalcRow(calc.id);
  const stub = CODE_RESULT_STUBS[calc.id] || { prev: "—", curr: "—" };
  CODE_RESULT_STUBS[calc.id] = { prev: stub.curr, curr: stub.curr };
  updateCodeResultStubs(calc.id);
  const applySource = lastFormulaTouchSource === "ai" ? "ai" : "manual";
  recordHistoryChange({
    objectKey: (calc.kind === "column" ? "column:" : "measure:") + calc.id,
    title: calc.name,
    description: "Updated calculation logic",
    kind: calc.kind === "column" ? "column" : "measure",
    source: applySource,
    status: "modified",
    diff: buildExpressionDiff(beforeFormula, formula),
    properties: [{ name: "Expression", before: beforeFormula.slice(0, 120), after: formula.slice(0, 120) }],
    validation: { tests: "Not run offline", standards: "—" },
  });
  lastFormulaTouchSource = "manual";
  appendBubble("assistant", "Applied — updated " + calcDisplayName(calc) + ".");
  setStatus("Applied " + calc.name);
  return true;
}

export function filterCodeCalcs(query: string) {
  const q = query.trim().toLowerCase();
  let visible = 0;
  document.querySelectorAll<HTMLLIElement>("#code-calc-list > li").forEach((li) => {
    const hay = (li.getAttribute("data-search") || "").toLowerCase();
    const show = !q || hay.includes(q);
    li.hidden = !show;
    if (show) visible += 1;
  });
  const empty = $("code-calc-empty");
  if (empty) empty.hidden = visible > 0;
}

export function renderCodeCalcs() {
  const list = $("code-calc-list");
  if (!list) return;
  list.innerHTML = activeCodeCalcs().map((calc) => {
    const kindLabel =
      calc.kind === "measure"
        ? "Measure"
        : "Column · " + (calc.table || "table");
    const search = [calc.name, calc.kind, calc.table || "", calc.ref].join(" ");
    const openCls = calc.id === openCodeCalcId ? " is-open" : "";
    return (
      '<li class="code-calc-item' + openCls + '" data-calc="' + calc.id +
      '" data-search="' + search.replace(/"/g, "&quot;") + '">' +
      '<div class="code-calc-meta">' +
      '<span class="code-calc-name">' + calc.name + "</span>" +
      '<span class="code-calc-kind">' + kindLabel + "</span>" +
      "</div>" +
      '<div class="code-calc-actions">' +
      '<button type="button" data-calc-open="' + calc.id + '">Open</button>' +
      '<button type="button" data-calc-ref="' + calc.id + '">Ref</button>' +
      "</div>" +
      "</li>"
    );
  }).join("");
}

export type CodeDockTab = "calcs" | "compare";

export function selectCodeDockTab(tab: CodeDockTab) {
  document.querySelectorAll<HTMLButtonElement>("[data-code-tab]").forEach((btn) => {
    const id = btn.getAttribute("data-code-tab") || "";
    btn.setAttribute("aria-selected", id === tab ? "true" : "false");
  });
  const calcs = $("code-panel-calcs");
  const compare = $("code-panel-compare");
  if (calcs) calcs.hidden = tab !== "calcs";
  if (compare) compare.hidden = tab !== "compare";
}

export function wireCodeStage() {
  renderCodeCalcs();

  const draft = $("code-draft") as HTMLTextAreaElement | null;
  if (draft) {
    pushCodeHistory(draft.value);
    captureCompareBaseline(draft.value);
    refreshCodeStandards(draft.value);
    updateCodeResultStubs(openCodeCalcId);
    const initial = activeCodeCalcs().find((c) => c.id === openCodeCalcId);
    updateCodeCalcTitle(initial ? calcDisplayName(initial) : "New calculation");
    updateCodeCalcKind(initial ? initial.kind : null);
    renderCalcContext(initial || null);
    renderInspectDocs(initial || null);
    draft.addEventListener("input", () => {
      if (codeHistoryQuiet) return;
      refreshCodeStandards(draft.value);
      if (codeHistoryTimer != null) window.clearTimeout(codeHistoryTimer);
      codeHistoryTimer = window.setTimeout(() => {
        pushCodeHistory(draft.value);
        codeHistoryTimer = null;
      }, 280);
    });
  }

  document.querySelectorAll<HTMLButtonElement>("[data-formula-tool]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = btn.getAttribute("data-formula-tool") || "";
      if (isFormulaToolId(id)) runFormulaTool(id);
    });
  });

  $("code-copy")?.addEventListener("click", () => copyCodeDraft());
  $("code-undo")?.addEventListener("click", () => undoCodeDraft());
  $("code-redo")?.addEventListener("click", () => redoCodeDraft());
  $("code-new-calc")?.addEventListener("click", () => startNewCalc());
  $("code-apply")?.addEventListener("click", () => applyCodeCalc());
  $("code-result-refresh")?.addEventListener("click", () => refreshCurrentResult());
  $("code-result-copy")?.addEventListener("click", () => copyCurrentResult());


  document.querySelectorAll<HTMLButtonElement>("[data-inspector-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.getAttribute("data-inspector-tab") as InspectorTab | null;
      if (tab) selectInspectorTab(tab);
    });
  });

  wireHistoryStage();
  $("inspect-open-history-stage")?.addEventListener("click", () => {
    openHistoryStageForChange(changesForObject(codeHistObjectKey)[0]?.id || null);
  });

  const search = $("code-calc-search") as HTMLInputElement | null;
  search?.addEventListener("input", () => filterCodeCalcs(search.value));

  $("code-calc-list")?.addEventListener("click", (e) => {
    const target = e.target as HTMLElement | null;
    if (!target) return;
    const openId = target.getAttribute("data-calc-open");
    const refId = target.getAttribute("data-calc-ref");
    if (openId) openCodeCalc(openId);
    else if (refId) refCodeCalc(refId);
  });

  document.querySelectorAll<HTMLButtonElement>("[data-code-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.getAttribute("data-code-tab");
      if (tab === "calcs" || tab === "compare") selectCodeDockTab(tab);
    });
  });
  selectCodeDockTab("calcs");

  const sideDock = $("code-side-dock");
  const collapseBtn = $("code-dock-collapse");
  const restoreBtn = $("code-dock-restore") as HTMLButtonElement | null;
  const setCodeDockCollapsed = (collapsed: boolean) => {
    if (!sideDock) return;
    sideDock.classList.toggle("is-collapsed", collapsed);
    collapseBtn?.setAttribute("aria-expanded", collapsed ? "false" : "true");
    if (restoreBtn) restoreBtn.hidden = !collapsed;
  };
  collapseBtn?.addEventListener("click", () => setCodeDockCollapsed(true));
  restoreBtn?.addEventListener("click", () => setCodeDockCollapsed(false));
}
export function isApplyChatIntent(q: string): boolean {
  return /^(?:please\s+)?apply(?:\s+(?:it|this|that|the\s+(?:formula|calc|calculation)))?\.?$/.test(q);
}

/** Demo/offline: Rune drives the formula box from chat phrases. */
export function tryDemoFormulaChat(text: string): boolean {
  const q = text.trim().toLowerCase();
  if (!q) return false;

  if (isApplyChatIntent(q)) {
    if (current !== "code") switchStage("code");
    // applyCodeCalc posts its own success/refusal bubble — don't double-post.
    const ok = applyCodeCalc();
    setPose(ok ? "celebrating" : "idle");
    if (ok) setStatus("Applied from chat");
    return true;
  }

  if (/\bhighlight\b/.test(q) && /\bsum\b/.test(q)) {
    if (current !== "code") switchStage("code");
    const ok = highlightCodeText("SUM");
    appendBubble(
      "assistant",
      ok
        ? "Highlighted SUM in the formula box — tweak it or ask me to rewrite to SUMX."
        : "I couldn't find SUM in the open formula. Open a calc that uses it, then ask again.",
    );
    setPose(ok ? "casting" : "idle");
    setStatus(ok ? "Highlighted SUM" : "Highlight missed");
    return true;
  }

  if ((/\brewrite\b/.test(q) || /\bchange\b/.test(q) || /\bconvert\b/.test(q)) && /\bsumx\b/.test(q)) {
    if (current !== "code") switchStage("code");
    const before = getCodeDraft();
    const rewritten = rewriteSalesAmountToSumx(before);
    if (!rewritten) {
      appendBubble(
        "assistant",
        "I need a Contoso-style SUM ( 'Fact Sales'[Amount] ) pattern open to rewrite to SUMX. Open Sales Amount, then ask again.",
      );
      setPose("idle");
      setStatus("Rewrite missed");
      return true;
    }
    setCodeDraft(rewritten, { focus: true });
    lastFormulaTouchSource = "ai";
    highlightCodeText("SUMX");
    appendBubble(
      "assistant",
      "Rewrote SUM → SUMX in the formula box (on the undo stack). Say “apply” when you want it committed to the calc list.",
    );
    setPose("casting");
    setStatus("Formula rewritten");
    return true;
  }

  const setMatch = text.match(/^(?:set|put|use)\s+formula\s*(?:to|=)\s*([\s\S]+)$/i);
  if (setMatch) {
    if (current !== "code") switchStage("code");
    setCodeDraft(setMatch[1].trim(), { focus: true });
    appendBubble("assistant", "Dropped that into the formula box. Undo works if you hate it; say “apply” to keep it.");
    setPose("casting");
    setStatus("Formula set from chat");
    return true;
  }

  return false;
}

/** Reset Code draft/new-calc state when the connected file changes. */
export function resetCodeSessionForFileChange() {
  draftingNewCalc = false;
  pendingNewCalcMeta = {};
  newCalcAwait = "ready";
  openCodeCalcId = null;
}

