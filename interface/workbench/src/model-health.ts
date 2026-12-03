/** Model Health dashboard — Contoso instrument panel (mock-aligned layout).
 *
 * Local audit only. Opening Health never prompts the model.
 * Ask Rune / Generate maintenance plan / Review plan focus the chat dock.
 * DAX Safety is diagnostic-only and is not folded into the weighted score.
 */

export type HealthTabId = "model" | "efficiency";

/** Chat suggestion chip label + prompt (Suggestions for you / Health starters).
 * Keep the prompt text identical to `CHAT_SUGGESTION_PROMPTS` / HTML `data-suggestion`
 * (shell policy requires the full sentence as a literal in workbench.ts). */
export const MAINTENANCE_PLAN_LABEL = "Generate maintenance plan";
export const MAINTENANCE_PLAN_PROMPT =
  "Generate a maintenance plan for this Contoso model from the current Model Health audit. Separate safe Rune-can-act fixes from items that need my decision. Preview every write and wait for approval — do not delete or rename anything automatically.";

export type ModelHealthDashboard = {
  title?: string;
  subtitle?: string;
  demo_mode?: boolean;
  empty?: boolean;
  empty_message?: string;
  error?: string;
  freshness?: {
    label?: string;
    timestamp?: string;
    scope?: string;
    status?: string;
    fingerprint?: string;
  };
  ask_rune_prompts?: Record<string, string>;
  /** Whole-model overview exports for the top-right Export Report pill. */
  report_types?: { id: string; label: string }[];
  export_formats?: { id: string; label: string }[];
  /** Category-scoped downloads under Health Trend (Report Center). */
  report_center?: ReportCenter;
  known_exclusions?: string[];
  inventory?: Inventory;
  trend?: TrendPoint[];
  findings?: FindingsByActor;
  /** @deprecated Prefer `findings`; kept for older bridge payloads. */
  who_acts?: WhoActs;
  clean_pass?: CleanPass;
  diagnostics?: DiagnosticCard[];
  audit?: {
    audit_id?: string;
    project_name?: string;
    project_id?: string;
    score_display?: number | null;
    score?: number | null;
    coverage?: number | null;
    status?: string;
    scope?: string;
    timestamp?: string;
    callouts?: Record<string, unknown>;
    category_metrics?: CategoryMetric[];
    recommendations?: Recommendation[];
    history?: HistoryRow[];
    methodology?: {
      title?: string;
      summary?: string;
      weights?: Record<string, number>;
      coverage_threshold?: number;
      scope?: string;
      limitations?: string[];
    };
    unavailable_checks?: string[];
  };
};

type Inventory = {
  tables?: number;
  columns?: number;
  measures?: number;
  relationships?: number;
  size_label?: string;
};

type TrendPoint = { label: string; score: number };

type WhoActs = {
  rune_can_act?: { title: string; detail?: string }[];
  needs_decision?: { title: string; detail?: string }[];
};

type FindingRow = {
  id: string;
  count: number;
  title: string;
  rule_id: string;
  reason: string;
  examples: string[];
  /** Safe-batch toggle (Rune can fix). Ignored when `cta_prompt` is set. */
  include_default?: boolean;
  /** Per-row CTA label — e.g. Include in pass / Draft descriptions. */
  cta_label?: string;
  /** When set, CTA focuses chat with this prompt (no auto AI). */
  cta_prompt?: string;
};

type FindingsByActor = {
  rune_can_fix: FindingRow[];
  needs_review: FindingRow[];
  helpers?: {
    rune_can_fix?: string;
    needs_review?: string;
  };
};

type CleanPass = {
  title?: string;
  edits?: number;
  deletes?: number;
  summary?: string;
  items?: string[];
};

type FindingsSegment = "rune_can_fix" | "needs_review";

type ReportCenterItem = {
  category: string;
  label: string;
  /** Local download id used in filenames / bridge when supported. */
  report_id: string;
  format: "markdown";
  /** Bridge report type when one already exists; otherwise local category markdown. */
  bridge_report?: string;
  note?: string;
  scored?: boolean;
};

type ReportCenter = {
  title?: string;
  helper?: string;
  items: ReportCenterItem[];
};

type DiagnosticCard = {
  id: string;
  label: string;
  score?: number | null;
  finding?: string;
  ask_rune_prompt?: string;
  scored?: boolean;
  note?: string;
};

type CategoryMetric = {
  category: string;
  label: string;
  weight: number;
  status: string;
  score?: number | null;
  coverage?: number | null;
  summary?: string;
  finding?: string | null;
  progress_label?: string | null;
  passed?: number | null;
  evaluated?: number | null;
  issue_count?: number | null;
  ask_rune_prompt?: string;
  details?: Record<string, unknown>;
};

type Recommendation = {
  recommendation_id: string;
  category: string;
  title: string;
  reason: string;
  affected_count: number;
  priority: number;
  severity: string;
  confidence: string;
  risk: string;
  suggested_next_action?: string | null;
  measurable_improvement?: string | null;
};

type HistoryRow = {
  session_id: string;
  latest_timestamp: string;
  overall_score_display?: number | null;
  coverage?: number | null;
  note?: string | null;
  comparable?: boolean;
  metrics?: Record<string, unknown>;
};

type ApiCall = <T = unknown>(name: string, ...args: unknown[]) => Promise<T | null>;

function $(id: string): HTMLElement | null {
  return document.getElementById(id);
}

function esc(value: unknown): string {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function downloadText(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function scoreClass(score: number | null | undefined): string {
  if (score == null) return "mh-score--withheld";
  if (score >= 90) return "mh-score--excellent";
  if (score >= 75) return "mh-score--good";
  if (score >= 60) return "mh-score--attention";
  return "mh-score--poor";
}

function progressPct(cat: { score?: number | null; passed?: number | null; evaluated?: number | null }): number {
  if (cat.score != null) return Math.max(0, Math.min(100, cat.score));
  if (cat.passed != null && cat.evaluated != null && cat.evaluated > 0) {
    return Math.max(0, Math.min(100, (100 * cat.passed) / cat.evaluated));
  }
  return 0;
}

function formatWhen(iso: string | undefined): string {
  if (!iso) return "—";
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return d.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

function calloutValue(callouts: Record<string, unknown> | undefined, key: string, fallback = "Not available"): string {
  const v = callouts?.[key];
  if (v == null || v === "") return fallback;
  return String(v);
}

const CATEGORY_ICONS: Record<string, string> = {
  bloat: "◉",
  definitions: "☰",
  maintenance: "⚒",
  naming: "Aa",
  folders: "▤",
  dax_safety: "⚡",
};

const DEFAULT_FINDINGS: Record<string, string> = {
  bloat: "Potential unused + duplicate logic",
  definitions: "9 missing business descriptions",
  maintenance: "2 broken references",
  naming: "3 naming Standards misses",
  folders: "6 measures without folders",
  dax_safety: "Magic numbers in DAX",
};

let lastDashboard: ModelHealthDashboard | null = null;
let askRuneHandler: ((prompt: string) => void) | null = null;
let findingsSegment: FindingsSegment = "rune_can_fix";
/** Local Include-in-pass selection — never auto-invokes the model. */
let includeSelection: Set<string> | null = null;

/** Contoso offline seed — mirrors core fixture display when the shell bridge is absent. */
export const OFFLINE_CONTOSO_DASHBOARD: ModelHealthDashboard = {
  title: "Model Health",
  subtitle: "Quality, efficiency and maintainability of your Power BI model.",
  demo_mode: true,
  empty: false,
  freshness: {
    label: "Completed",
    timestamp: "2026-12-02T14:12:00-05:00",
    scope: "metadata-only",
    status: "complete",
    fingerprint: "pbip-meta-contoso-v3",
  },
  inventory: {
    tables: 6,
    columns: 42,
    measures: 28,
    relationships: 8,
    size_label: "Not available",
  },
  trend: [
    { label: "S1", score: 62 },
    { label: "S2", score: 68 },
    { label: "S3", score: 74 },
    { label: "S4", score: 80 },
    { label: "S5", score: 83 },
  ],
  findings: {
    helpers: {
      rune_can_fix: "Non-breaking. Rune applies these as one approved batch with a checkpoint.",
      needs_review:
        "Rune drafts the change; you approve each one because meaning or names change.",
    },
    rune_can_fix: [
      {
        id: "fmt-01",
        count: 11,
        title: "Missing format strings",
        rule_id: "FMT-01",
        reason: "Visuals show raw decimals; users guess units.",
        examples: ["[Margin %]", "[AOV]", "[Units Sold]", "+8 more"],
        include_default: true,
        cta_label: "Include in pass",
      },
      {
        id: "vis-02",
        count: 8,
        title: "Key / ID columns still visible",
        rule_id: "VIS-02",
        reason: "Surrogate keys clutter field lists without helping analysts.",
        examples: ["FactSales[SalesKey]", "DimProduct[ProductKey]", "+6 more"],
        include_default: true,
        cta_label: "Include in pass",
      },
      {
        id: "doc-03",
        count: 9,
        title: "Missing business descriptions",
        rule_id: "DOC-03",
        reason: "Business-facing measures lack persisted descriptions.",
        examples: ["[Sales Amount]", "[YoY Growth]", "[GM%]", "+6 more"],
        include_default: true,
        cta_label: "Include in pass",
      },
      {
        id: "fld-04",
        count: 6,
        title: "Measures without display folders",
        rule_id: "FLD-04",
        reason: "Eligible measures sit at the root with no folder assignment.",
        examples: ["[YoY Growth]", "[AOV]", "+4 more"],
        include_default: true,
        cta_label: "Include in pass",
      },
    ],
    needs_review: [
      {
        id: "doc-01",
        count: 12,
        title: "Business measures undocumented",
        rule_id: "DOC-01",
        reason: "Used on 5+ visuals each, no description.",
        examples: ["[Sales Base]", "[Net Margin]", "[Comp Sales]", "+9"],
        cta_label: "Draft descriptions",
        cta_prompt:
          "Draft business descriptions for undocumented Contoso measures flagged by DOC-01 " +
          "([Sales Base], [Net Margin], [Comp Sales], and related). Use available model evidence, " +
          "flag assumptions, and show proposed edits for my approval — do not write yet.",
      },
      {
        id: "dax-09",
        count: 14,
        title: "Hard-coded values in DAX",
        rule_id: "DAX-09",
        reason: "Literal dates and thresholds silently go stale.",
        examples: ["DATE(2025,1,1) in [YTD Plan]", "0.35 in [Margin Gate]", "+12"],
        cta_label: "Propose parameters",
        cta_prompt:
          "Propose parameters (or measures) to replace hard-coded DAX literals flagged by DAX-09 " +
          "in Contoso ([YTD Plan], [Margin Gate], and related). Show before/after and wait for approval.",
      },
      {
        id: "perf-03",
        count: 4,
        title: "Calc columns better as measures",
        rule_id: "PERF-03",
        reason: "Stored per row; only ever aggregated.",
        examples: ["fact_Sales[Line Margin]", "fact_Sales[Disc Amt]", "+2"],
        cta_label: "Show rewrite",
        cta_prompt:
          "Show a measure rewrite for Contoso calculated columns flagged by PERF-03 " +
          "(fact_Sales[Line Margin], fact_Sales[Disc Amt], and related). Explain tradeoffs and wait for approval.",
      },
      {
        id: "nam-01",
        count: 13,
        title: "Naming drift",
        rule_id: "NAM-01",
        reason: "41 downstream references would change.",
        examples: ["sales_amt", "Kpi Score", "Units LY", "+10"],
        cta_label: "Plan renames",
        cta_prompt:
          "Plan renames for Contoso naming drift flagged by NAM-01 (sales_amt, Kpi Score, Units LY, and related). " +
          "Check collisions and downstream references; show a safe rename plan for approval.",
      },
    ],
  },
  clean_pass: {
    title: "Clean pass 1",
    edits: 34,
    deletes: 0,
    summary: "I can clear 34 safe findings in one pass. Here's the plan.",
    items: [
      "Set 11 missing format strings",
      "Hide 8 key / ID columns",
      "Draft 9 business descriptions",
      "Assign 6 display folders",
    ],
  },
  diagnostics: [
    {
      id: "dax_safety",
      label: "DAX Safety",
      score: 78,
      finding: "Magic numbers in DAX",
      scored: false,
      note: "Diagnostic only — not in the weighted health score",
      ask_rune_prompt:
        "Review DAX safety findings in this project (magic numbers, brittle patterns). " +
        "Explain risks and propose safer rewrites for my approval. Do not change expressions without approval.",
    },
  ],
  ask_rune_prompts: {
    bloat:
      "Review the bloat findings in this project. Identify safe cleanup opportunities, explain reference and external-consumer risks, and propose a prioritized plan. Do not delete or consolidate anything without my approval.",
    definitions:
      "Help improve documentation coverage. Review the missing or placeholder definitions, prioritize business-facing measures, and draft business and technical descriptions using available evidence. Flag assumptions and show proposed edits for approval.",
    maintenance:
      "Review maintenance and integrity findings, starting with confirmed high-impact issues. Explain the risks, propose fixes or validation steps, and preview changes before applying anything.",
    naming:
      "Review naming violations against our active Standards. Propose consistent names, check collisions and dependencies, and show a safe rename plan for approval. If rules are missing, help me establish them first.",
    folders:
      "Review folder organization. Suggest logical display-folder groupings, identify unorganized objects and inconsistent folder names, and prepare a folder assignment plan for my approval.",
    dax_safety:
      "Review DAX safety findings in this project (magic numbers, brittle patterns). Explain risks and propose safer rewrites for my approval. Do not change expressions without approval.",
  },
  report_types: [
    { id: "executive", label: "Executive Health Summary" },
    { id: "full", label: "Full Audit Report" },
    { id: "action_plan", label: "Maintenance Action Plan" },
    { id: "history", label: "Health History Summary" },
  ],
  export_formats: [
    { id: "markdown", label: "Markdown" },
    { id: "json", label: "JSON" },
  ],
  report_center: {
    title: "Report Center",
    helper: "Category Markdown from the audit · Export Report stays whole-model · PDF/CSV later",
    items: [
      {
        category: "bloat",
        label: "Bloat & efficiency",
        report_id: "category-bloat",
        format: "markdown",
        bridge_report: "bloat",
      },
      {
        category: "definitions",
        label: "Definitions & docs",
        report_id: "category-definitions",
        format: "markdown",
      },
      {
        category: "maintenance",
        label: "Maintenance",
        report_id: "category-maintenance",
        format: "markdown",
      },
      {
        category: "naming",
        label: "Naming consistency",
        report_id: "category-naming",
        format: "markdown",
      },
      {
        category: "folders",
        label: "Folder organization",
        report_id: "category-folders",
        format: "markdown",
      },
      {
        category: "dax_safety",
        label: "DAX Safety",
        report_id: "category-dax-safety",
        format: "markdown",
        note: "Diagnostic only",
        scored: false,
      },
    ],
  },
  known_exclusions: [
    "Measured storage footprint (not authorized in this session)",
    "Runtime refresh traces (not collected)",
    "DAX Safety is diagnostic-only and is not folded into the weighted score",
  ],
  audit: {
    audit_id: "audit-contoso-demo-001",
    project_id: "contoso-sales",
    project_name: "Contoso Sales",
    score: 82.5,
    score_display: 83,
    coverage: 1,
    status: "complete",
    scope: "metadata-only",
    timestamp: "2026-12-02T14:12:00-05:00",
    callouts: {
      health_score: 82.5,
      health_score_display: 83,
      health_band: "Good",
      coverage_label: "100% coverage · metadata-only",
      score_delta_label: "+3 vs previous session",
      bloat_risk_label: "Moderate · 7 potential unused · 2 duplicate groups",
      definition_coverage_label: "36/45 (80%)",
      naming_consistency_label: "57/60 (95%)",
      folder_organization_label: "34/40 (85%)",
      maintenance_label: "3 confirmed · 1 critical · 5 to review",
    },
    category_metrics: [
      {
        category: "bloat",
        label: "Bloat & efficiency",
        weight: 0.25,
        status: "measured",
        score: 70,
        finding: "Potential unused + duplicates",
        summary: "Moderate bloat risk · 7 potential unused · 2 duplicate groups",
        ask_rune_prompt:
          "Review the bloat findings in this project. Identify safe cleanup opportunities, explain reference and external-consumer risks, and propose a prioritized plan. Do not delete or consolidate anything without my approval.",
      },
      {
        category: "definitions",
        label: "Definitions & docs",
        weight: 0.25,
        status: "measured",
        score: 80,
        finding: "9 missing descriptions",
        summary: "36 of 45 eligible objects have meaningful descriptions",
        ask_rune_prompt:
          "Help improve documentation coverage. Review the missing or placeholder definitions, prioritize business-facing measures, and draft business and technical descriptions using available evidence. Flag assumptions and show proposed edits for approval.",
      },
      {
        category: "maintenance",
        label: "Maintenance",
        weight: 0.2,
        status: "measured",
        score: 90,
        finding: "2 broken references",
        summary: "3 confirmed issues · 1 critical · 5 review candidates",
        ask_rune_prompt:
          "Review maintenance and integrity findings, starting with confirmed high-impact issues. Explain the risks, propose fixes or validation steps, and preview changes before applying anything.",
      },
      {
        category: "naming",
        label: "Naming consistency",
        weight: 0.15,
        status: "measured",
        score: 95,
        finding: "3 Standards misses",
        summary: "57 of 60 objects pass active naming Standards",
        ask_rune_prompt:
          "Review naming violations against our active Standards. Propose consistent names, check collisions and dependencies, and show a safe rename plan for approval. If rules are missing, help me establish them first.",
      },
      {
        category: "folders",
        label: "Folder organization",
        weight: 0.15,
        status: "measured",
        score: 85,
        finding: "6 without folders",
        summary: "34 of 40 eligible objects meet folder placement rules",
        ask_rune_prompt:
          "Review folder organization. Suggest logical display-folder groupings, identify unorganized objects and inconsistent folder names, and prepare a folder assignment plan for my approval.",
      },
    ],
    recommendations: [],
    history: [
      {
        session_id: "session-contoso-prev",
        latest_timestamp: "2026-12-01T11:40:00-05:00",
        overall_score_display: 80,
        coverage: 1,
      },
      {
        session_id: "session-contoso-demo",
        latest_timestamp: "2026-12-02T14:12:00-05:00",
        overall_score_display: 83,
        coverage: 1,
        note: "Current session baseline",
      },
    ],
    methodology: {
      title: "How the health score works",
      summary:
        "Weighted maintenance indicator from five local metadata categories. DAX Safety is shown as a diagnostic callout and is not included in the weighted score. AI Efficiency cost stays on its sibling tab.",
      weights: {
        bloat: 0.25,
        definitions: 0.25,
        maintenance: 0.2,
        naming: 0.15,
        folders: 0.15,
      },
      coverage_threshold: 0.7,
      scope: "metadata-only",
      limitations: [
        "Missing inbound references do not prove global non-use.",
        "Storage footprint is Not available in metadata-only scope.",
        "DAX Safety is diagnostic-only for this pass.",
      ],
    },
  },
};

export function setModelHealthAskRuneHandler(handler: (prompt: string) => void) {
  askRuneHandler = handler;
}

function enrichDashboard(dash: ModelHealthDashboard): ModelHealthDashboard {
  // Bridge payloads may omit panel chrome fields — fill Contoso defaults without inventing score math.
  const base = OFFLINE_CONTOSO_DASHBOARD;
  return {
    ...base,
    ...dash,
    subtitle: dash.subtitle || base.subtitle,
    inventory: dash.inventory || base.inventory,
    trend: dash.trend || base.trend,
    findings: dash.findings || base.findings,
    who_acts: dash.who_acts || base.who_acts,
    clean_pass: dash.clean_pass || base.clean_pass,
    diagnostics: dash.diagnostics || base.diagnostics,
    report_center: dash.report_center || base.report_center,
    report_types: dash.report_types || base.report_types,
    ask_rune_prompts: { ...base.ask_rune_prompts, ...(dash.ask_rune_prompts || {}) },
    audit: dash.audit
      ? {
          ...dash.audit,
          category_metrics: (dash.audit.category_metrics || []).map((c) => ({
            ...c,
            finding:
              c.finding ||
              (typeof c.details?.finding === "string" ? c.details.finding : null) ||
              DEFAULT_FINDINGS[c.category] ||
              c.summary ||
              "",
            label: shortenLabel(c.label, c.category),
          })),
        }
      : base.audit,
  };
}

function ensureIncludeSelection(findings: FindingsByActor) {
  if (includeSelection) return;
  includeSelection = new Set<string>();
  for (const row of [...findings.rune_can_fix, ...findings.needs_review]) {
    if (row.include_default) includeSelection.add(row.id);
  }
}

function findingsPanelHtml(findings: FindingsByActor, segment: FindingsSegment): string {
  ensureIncludeSelection(findings);
  const runeN = findings.rune_can_fix.length;
  const reviewN = findings.needs_review.length;
  const rows = segment === "rune_can_fix" ? findings.rune_can_fix : findings.needs_review;
  const helper =
    (findings.helpers && findings.helpers[segment]) ||
    (segment === "rune_can_fix"
      ? "Non-breaking. Rune applies these as one approved batch with a checkpoint."
      : "Rune drafts the change; you approve each one because meaning or names change.");

  return `<section class="mh-findings" aria-label="Findings, sorted by who acts">
    <h3>Findings, sorted by who acts</h3>
    <div class="mh-findings-seg" role="tablist" aria-label="Findings by actor">
      <button type="button" role="tab" class="mh-findings-tab${segment === "rune_can_fix" ? " is-active" : ""}"
        id="mh-findings-tab-rune" data-findings-segment="rune_can_fix"
        aria-selected="${segment === "rune_can_fix" ? "true" : "false"}"
        aria-controls="mh-findings-list">
        Rune can fix <span class="mh-findings-count tabular">${runeN}</span>
      </button>
      <button type="button" role="tab" class="mh-findings-tab${segment === "needs_review" ? " is-active" : ""}"
        id="mh-findings-tab-review" data-findings-segment="needs_review"
        aria-selected="${segment === "needs_review" ? "true" : "false"}"
        aria-controls="mh-findings-list">
        Needs your review <span class="mh-findings-count tabular">${reviewN}</span>
      </button>
    </div>
    <p class="mh-findings-helper muted" id="mh-findings-helper">${esc(helper)}</p>
    <div class="mh-findings-list" id="mh-findings-list" role="tabpanel" data-segment="${segment}">
      ${rows.map((row) => findingRowHtml(row, segment)).join("") || `<p class="muted">No findings in this bucket.</p>`}
    </div>
  </section>`;
}

function reportCenterHtml(center: ReportCenter): string {
  const items = center.items || [];
  return `<section class="mh-report-center" aria-label="Report Center">
    <h3>${esc(center.title || "Report Center")}</h3>
    <p class="mh-rc-helper muted">${esc(
      center.helper ||
        "Category-scoped downloads from the completed audit. Export Report (top right) is the whole-model overview.",
    )}</p>
    <ul class="mh-rc-list">
      ${items
        .map(
          (item) => `<li class="mh-rc-row">
        <div class="mh-rc-copy">
          <span class="mh-rc-icon" aria-hidden="true">${esc(CATEGORY_ICONS[item.category] || "•")}</span>
          <div>
            <strong>${esc(item.label)}</strong>
            <span class="muted">${esc(item.note || "Markdown · local audit")}</span>
          </div>
        </div>
        <button type="button" class="mh-rc-download"
          data-rc-category="${esc(item.category)}"
          data-rc-report="${esc(item.report_id)}"
          data-rc-bridge="${esc(item.bridge_report || "")}"
          data-rc-format="${esc(item.format || "markdown")}">
          Download
        </button>
      </li>`,
        )
        .join("")}
    </ul>
    <p class="mh-rc-status muted" id="mh-rc-status" hidden></p>
  </section>`;
}

function findingRowHtml(row: FindingRow, segment: FindingsSegment): string {
  const examples = (row.examples || []).map(esc).join(" · ");
  const countTone = segment === "needs_review" ? "mh-finding-count--review" : "mh-finding-count--safe";
  const isAsk = Boolean(row.cta_prompt);
  const label = row.cta_label || (isAsk ? "Review with Rune" : "Include in pass");
  let cta: string;
  if (isAsk) {
    cta = `<button type="button" class="mh-finding-cta"
        data-ask-rune="${esc(row.cta_prompt || "")}">${esc(label)}</button>`;
  } else {
    const included = includeSelection?.has(row.id) ?? !!row.include_default;
    cta = `<button type="button" class="mh-finding-cta mh-include${included ? " is-included" : ""}"
        data-include-finding="${esc(row.id)}"
        aria-pressed="${included ? "true" : "false"}">${esc(label)}</button>`;
  }
  return `<article class="mh-finding-row" data-finding-id="${esc(row.id)}">
    <div class="mh-finding-count tabular ${countTone}">${esc(row.count)}</div>
    <div class="mh-finding-body">
      <div class="mh-finding-title-row">
        <strong>${esc(row.title)}</strong>
        <span class="mh-finding-rule">${esc(row.rule_id)}</span>
      </div>
      <p class="mh-finding-reason">${esc(row.reason)}</p>
      ${examples ? `<p class="mh-finding-examples">${examples}</p>` : ""}
      ${cta}
    </div>
  </article>`;
}

function shortenLabel(label: string, category: string): string {
  if (category === "definitions") return "Definitions & docs";
  if (category === "maintenance") return "Maintenance";
  if (category === "bloat") return "Bloat & efficiency";
  return label;
}

function gaugeSvg(score: number | null | undefined): string {
  const value = typeof score === "number" ? Math.max(0, Math.min(100, score)) : 0;
  const r = 42;
  const c = 2 * Math.PI * r;
  const offset = c * (1 - value / 100);
  const label = score == null ? "—" : String(score);
  return `<svg class="mh-gauge-svg" viewBox="0 0 110 110" aria-hidden="true">
    <circle class="mh-gauge-track" cx="55" cy="55" r="${r}" />
    <circle class="mh-gauge-value" cx="55" cy="55" r="${r}"
      stroke-dasharray="${c.toFixed(2)}" stroke-dashoffset="${offset.toFixed(2)}" />
  </svg>
  <div class="mh-gauge-readout">
    <p class="mh-gauge-score tabular"><span>${esc(label)}</span><small>/ 100</small></p>
  </div>`;
}

function trendSvg(points: TrendPoint[]): string {
  if (!points.length) return `<p class="muted">No comparable sessions yet.</p>`;
  const w = 280;
  const h = 72;
  const pad = 8;
  const xs = points.map((_, i) => pad + (i * (w - pad * 2)) / Math.max(points.length - 1, 1));
  const ys = points.map((p) => {
    const t = (100 - Math.max(0, Math.min(100, p.score))) / 100;
    return pad + t * (h - pad * 2);
  });
  const poly = xs.map((x, i) => `${x},${ys[i]}`).join(" ");
  const delta = points[points.length - 1].score - points[0].score;
  const deltaLabel = `${delta >= 0 ? "+" : ""}${delta} points`;
  return `<div class="mh-trend-head">
      <h3>Health Trend</h3>
      <span class="mh-trend-delta">${esc(deltaLabel)}</span>
    </div>
    <svg class="mh-trend-svg" viewBox="0 0 ${w} ${h}" role="img" aria-label="Health score trend">
      <polyline class="mh-trend-line" points="${poly}" />
      ${xs
        .map(
          (x, i) =>
            `<circle class="mh-trend-dot" cx="${x}" cy="${ys[i]}" r="3.5" />
             <text class="mh-trend-label" x="${x}" y="${h - 2}">${esc(points[i].label)}</text>`,
        )
        .join("")}
    </svg>`;
}

function categoryCard(cat: CategoryMetric): string {
  const pct = progressPct(cat);
  const scoreLabel = cat.score != null ? String(Math.round(cat.score)) : "—";
  const finding = cat.finding || DEFAULT_FINDINGS[cat.category] || "";
  const prompt = cat.ask_rune_prompt || "";
  const icon = CATEGORY_ICONS[cat.category] || "•";
  return `<article class="mh-cat-card" data-category="${esc(cat.category)}">
    <div class="mh-cat-icon" aria-hidden="true">${esc(icon)}</div>
    <h4>${esc(cat.label)}</h4>
    <p class="mh-cat-score tabular">${esc(scoreLabel)}</p>
    <div class="mh-progress" aria-hidden="true"><span style="width:${pct}%"></span></div>
    ${finding ? `<p class="mh-finding">${esc(finding)}</p>` : `<p class="mh-finding mh-finding--empty">&nbsp;</p>`}
    <button type="button" class="mh-ask" data-ask-rune="${esc(prompt)}" ${prompt ? "" : "disabled"}>Ask Rune</button>
  </article>`;
}

function diagnosticCard(diag: DiagnosticCard): string {
  const pct = typeof diag.score === "number" ? diag.score : 0;
  const prompt = diag.ask_rune_prompt || "";
  const icon = CATEGORY_ICONS[diag.id] || "•";
  return `<article class="mh-cat-card mh-cat-card--diagnostic" data-category="${esc(diag.id)}" title="${esc(diag.note || "Diagnostic only")}">
    <div class="mh-cat-icon" aria-hidden="true">${esc(icon)}</div>
    <h4>${esc(diag.label)} <span class="mh-diag-tag">Diagnostic</span></h4>
    <p class="mh-cat-score tabular">${diag.score == null ? "—" : esc(Math.round(diag.score))}</p>
    <div class="mh-progress" aria-hidden="true"><span style="width:${pct}%"></span></div>
    <p class="mh-finding">${esc(diag.finding || "")}</p>
    <button type="button" class="mh-ask" data-ask-rune="${esc(prompt)}" ${prompt ? "" : "disabled"}>Ask Rune</button>
  </article>`;
}

export function renderModelHealthDashboard(dash: ModelHealthDashboard | null) {
  const root = $("health-model");
  if (!root) return;
  lastDashboard = dash;

  if (!dash || dash.empty || !dash.audit) {
    root.innerHTML = `<div class="mh-empty">${esc(dash?.empty_message || "Model health is unavailable right now.")}</div>`;
    return;
  }

  const panel = enrichDashboard(dash);
  lastDashboard = panel;
  const audit = panel.audit!;
  const callouts = audit.callouts || {};
  const score = audit.score_display;
  const band = calloutValue(callouts, "health_band", "Good");
  const cats = audit.category_metrics || [];
  const method = audit.methodology || {};
  const reportTypes = panel.report_types || [];
  const formats = panel.export_formats || [];
  const inv = panel.inventory || {};
  const trend = panel.trend || [];
  const findings = panel.findings || OFFLINE_CONTOSO_DASHBOARD.findings!;
  const diagnostics = panel.diagnostics || [];

  const inventoryLine = [
    inv.tables != null ? `${inv.tables} tables` : null,
    inv.columns != null ? `${inv.columns} cols` : null,
    inv.measures != null ? `${inv.measures} msr` : null,
  ]
    .filter(Boolean)
    .join(" · ");

  root.innerHTML = `
    <header class="mh-header">
      <div class="mh-header-copy">
        <h2>${esc(panel.title || "Model Health")}</h2>
        <p class="muted">${esc(panel.subtitle || "")}</p>
        <p class="mh-freshness-inline muted">
          ${esc(panel.freshness?.scope || audit.scope || "metadata-only")}
          · Last completed ${esc(formatWhen(panel.freshness?.timestamp || audit.timestamp))}
          · <button type="button" class="mh-info" id="mh-method-toggle" aria-expanded="false" aria-controls="mh-method-panel">How scoring works</button>
        </p>
      </div>
      <div class="mh-header-meta">
        <div class="mh-model-size">
          <span class="mh-meta-label">Model size</span>
          <strong>${esc(inv.size_label || "Not available")}</strong>
          <span class="muted">${esc(inventoryLine)}</span>
        </div>
        <div class="mh-export-wrap">
          <button type="button" class="mh-export-toggle" id="mh-export-toggle" aria-expanded="false" aria-controls="mh-export-popover" aria-haspopup="true">
            <svg class="mh-export-icon" viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
              <path d="M8 2.5v7M8 9.5 5.5 7M8 9.5 10.5 7M3.5 12.5h9" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
            <span class="mh-export-label">Export Report</span>
            <span class="mh-export-divider" aria-hidden="true"></span>
            <svg class="mh-export-chevron" viewBox="0 0 12 12" width="10" height="10" aria-hidden="true">
              <path d="M2.5 4.2 6 7.8 9.5 4.2" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </button>
          <div class="mh-export-popover" id="mh-export-popover" hidden>
            <p class="mh-export-hint muted">Whole-model overview. Category reports are in Report Center below Health Trend.</p>
            <label>
              <span>Report</span>
              <select id="mh-report-type">
                ${reportTypes.map((r) => `<option value="${esc(r.id)}">${esc(r.label)}</option>`).join("")}
              </select>
            </label>
            <label>
              <span>Format</span>
              <select id="mh-report-format">
                ${formats.map((f) => `<option value="${esc(f.id)}">${esc(f.label)}</option>`).join("")}
              </select>
            </label>
            <button type="button" class="primary" id="mh-export">Download</button>
            <p class="mh-report-status muted" id="mh-report-status" hidden></p>
          </div>
        </div>
      </div>
    </header>

    <aside class="mh-method" id="mh-method-panel" hidden>
      <h3>${esc(method.title || "How the health score works")}</h3>
      <p>${esc(method.summary || "")}</p>
      <ul>
        ${Object.entries(method.weights || {})
          .map(([k, v]) => `<li>${esc(k)} · ${Math.round(Number(v) * 100)}%</li>`)
          .join("")}
      </ul>
      <p class="muted">Coverage threshold ${esc(String(Math.round((method.coverage_threshold || 0.7) * 100)))}%. ${(method.limitations || []).map(esc).join(" ")}</p>
    </aside>

    <section class="mh-top" aria-label="Health overview">
      <div class="mh-gauge ${scoreClass(typeof score === "number" ? score : null)}">
        ${gaugeSvg(typeof score === "number" ? score : null)}
        <span class="mh-band-pill">${score == null ? "Withheld" : esc(band)}</span>
        <p class="mh-gauge-meta muted">${esc(calloutValue(callouts, "coverage_label"))}</p>
      </div>
      <div class="mh-cat-row" role="list">
        ${cats.map(categoryCard).join("")}
        ${diagnostics.map(diagnosticCard).join("")}
      </div>
    </section>

    <div class="mh-bottom">
      <div class="mh-left-stack">
        <section class="mh-trend" aria-label="Health trend">
          ${trendSvg(trend)}
        </section>
        ${reportCenterHtml(panel.report_center || OFFLINE_CONTOSO_DASHBOARD.report_center!)}
      </div>
      ${findingsPanelHtml(findings, findingsSegment)}
    </div>
  `;

  wireDashboardInteractions();
}

function wireDashboardInteractions() {
  $("mh-method-toggle")?.addEventListener("click", () => {
    const panel = $("mh-method-panel");
    const btn = $("mh-method-toggle");
    if (!panel || !btn) return;
    const open = panel.hasAttribute("hidden");
    panel.toggleAttribute("hidden", !open);
    btn.setAttribute("aria-expanded", open ? "true" : "false");
  });

  $("mh-export-toggle")?.addEventListener("click", () => {
    const pop = $("mh-export-popover");
    const btn = $("mh-export-toggle");
    if (!pop || !btn) return;
    const open = pop.hasAttribute("hidden");
    pop.toggleAttribute("hidden", !open);
    btn.setAttribute("aria-expanded", open ? "true" : "false");
  });

  document.querySelectorAll<HTMLButtonElement>("#health-model [data-ask-rune]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const prompt = btn.getAttribute("data-ask-rune") || "";
      if (prompt && askRuneHandler) askRuneHandler(prompt);
    });
  });

  document.querySelectorAll<HTMLButtonElement>("#health-model [data-findings-segment]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const next = btn.getAttribute("data-findings-segment") as FindingsSegment | null;
      if (!next || next === findingsSegment) return;
      findingsSegment = next;
      if (lastDashboard) renderModelHealthDashboard(lastDashboard);
    });
  });

  document.querySelectorAll<HTMLButtonElement>("#health-model [data-include-finding]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = btn.getAttribute("data-include-finding");
      if (!id || !includeSelection) return;
      if (includeSelection.has(id)) includeSelection.delete(id);
      else includeSelection.add(id);
      const on = includeSelection.has(id);
      btn.classList.toggle("is-included", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
  });
}

const OVERVIEW_REPORT_LABELS: Record<string, string> = {
  executive: "Executive Health Summary",
  full: "Full Audit Report",
  action_plan: "Maintenance Action Plan",
  history: "Health History Summary",
};

function offlineFooter(): string[] {
  return [
    "---",
    "Generated locally from the completed audit snapshot. No AI request was made for this export.",
  ];
}

function offlineHeader(dash: ModelHealthDashboard, report: string): string[] {
  const audit = dash.audit;
  const label = OVERVIEW_REPORT_LABELS[report] || OVERVIEW_REPORT_LABELS.executive;
  return [
    `# ${label}`,
    "",
    `- Project: ${audit?.project_name || "Contoso Sales"}`,
    `- Scope: ${audit?.scope || "metadata-only"}`,
    `- Audit: ${audit?.audit_id || "—"} · ${formatWhen(audit?.timestamp || dash.freshness?.timestamp)}`,
    `- Score: ${audit?.score_display ?? "—"} (${(audit?.callouts || {}).health_band || ""})`,
    `- ${(audit?.callouts || {}).coverage_label || ""}`,
    "",
  ];
}

function offlineCategoryLines(dash: ModelHealthDashboard): string[] {
  const cats = dash.audit?.category_metrics || [];
  if (!cats.length) return [];
  return [
    "## Categories",
    "",
    ...cats.map((c) => `- ${c.label}: ${c.score ?? c.status} — ${c.finding || c.summary || ""}`),
    "",
  ];
}

function offlineActionLines(dash: ModelHealthDashboard): string[] {
  const lines = ["## Recommended actions", ""];
  const recs = dash.audit?.recommendations || [];
  if (recs.length) {
    for (const rec of recs) {
      lines.push(
        `${rec.priority}. **${rec.title}** (${rec.category}) — ${rec.reason} · ${rec.affected_count} objects · ${rec.confidence}`,
      );
    }
    lines.push("");
    return lines;
  }
  // Contoso offline seed stores actions under Findings when recommendations are empty.
  const findings = dash.findings;
  const rune = findings?.rune_can_fix || [];
  const review = findings?.needs_review || [];
  if (!rune.length && !review.length) {
    lines.push("_No supported issues found._", "");
    return lines;
  }
  let n = 1;
  for (const row of rune) {
    lines.push(
      `${n}. **${row.title}** (Rune can fix) — ${row.reason} · ${row.count} objects · ${row.rule_id}`,
    );
    n += 1;
  }
  for (const row of review) {
    lines.push(
      `${n}. **${row.title}** (Needs review) — ${row.reason} · ${row.count} objects · ${row.rule_id}`,
    );
    n += 1;
  }
  lines.push("");
  return lines;
}

function offlineHistoryLines(dash: ModelHealthDashboard): string[] {
  const lines = ["## Session history", ""];
  const history = dash.audit?.history || [];
  if (history.length) {
    for (const row of history) {
      lines.push(
        `- ${formatWhen(row.latest_timestamp)}: score ${row.overall_score_display ?? "—"} · coverage ${
          row.coverage == null ? "—" : row.coverage
        }${row.note ? ` · ${row.note}` : ""}`,
      );
    }
  } else if (dash.trend?.length) {
    for (const point of dash.trend) {
      lines.push(`- ${point.label}: score ${point.score}`);
    }
  } else {
    lines.push("_No prior sessions recorded._");
  }
  lines.push("");
  return lines;
}

function offlineFindingsLines(dash: ModelHealthDashboard): string[] {
  const lines = ["## Findings", ""];
  const findings = dash.findings;
  const rune = findings?.rune_can_fix || [];
  const review = findings?.needs_review || [];
  if (!rune.length && !review.length) {
    lines.push("_No findings in this snapshot._", "");
    return lines;
  }
  for (const row of [...rune, ...review]) {
    lines.push(`- \`${row.rule_id}\` ${row.title}: ${row.reason} (${row.count})`);
  }
  lines.push("");
  return lines;
}

function offlineMethodologyLines(dash: ModelHealthDashboard): string[] {
  const method = dash.audit?.methodology;
  if (!method) return [];
  const lines = ["## Methodology", "", method.summary || "", ""];
  for (const limit of method.limitations || []) {
    lines.push(`- ${limit}`);
  }
  if (method.limitations?.length) lines.push("");
  return lines;
}

/** Offline Contoso overview Markdown — title + body match the selected report type. */
function offlineOverviewMarkdown(dash: ModelHealthDashboard, report: string): string {
  const kind = OVERVIEW_REPORT_LABELS[report] ? report : "executive";
  const lines = offlineHeader(dash, kind);

  if (kind === "executive" || kind === "full") {
    lines.push(...offlineCategoryLines(dash));
  }
  if (kind === "executive" || kind === "full" || kind === "action_plan") {
    lines.push(...offlineActionLines(dash));
  }
  if (kind === "full") {
    lines.push(...offlineFindingsLines(dash));
    lines.push(...offlineMethodologyLines(dash));
  }
  if (kind === "history") {
    lines.push(...offlineHistoryLines(dash));
  }
  if (kind === "action_plan") {
    lines.push(
      "## Next steps",
      "",
      "Open Health → understand the issues → Ask Rune for help → approve improvements → watch the health score improve.",
      "",
    );
  }

  lines.push(...offlineFooter());
  return lines.join("\n");
}

/** Offline Contoso overview JSON — report_type matches the selected export. */
function offlineOverviewJson(dash: ModelHealthDashboard, report: string): string {
  const kind = OVERVIEW_REPORT_LABELS[report] ? report : "executive";
  const payload: Record<string, unknown> = {
    report_type: kind,
    report_label: OVERVIEW_REPORT_LABELS[kind],
    audit: dash.audit || null,
  };
  if (kind === "action_plan") {
    payload.recommendations = dash.audit?.recommendations || [];
    payload.findings = dash.findings || null;
  } else if (kind === "history") {
    payload.history = dash.audit?.history || [];
    payload.trend = dash.trend || [];
  } else if (kind === "full") {
    payload.findings = dash.findings || null;
    payload.diagnostics = dash.diagnostics || [];
    payload.inventory = dash.inventory || null;
  }
  return JSON.stringify(payload, null, 2);
}

function offlineCategoryMarkdown(dash: ModelHealthDashboard, category: string): string {
  const audit = dash.audit;
  const project = audit?.project_name || "Contoso Sales";
  const cat = (audit?.category_metrics || []).find((c) => c.category === category);
  const diag = (dash.diagnostics || []).find((d) => d.id === category);
  const label = cat?.label || diag?.label || category;
  const score = cat?.score ?? diag?.score;
  const finding = cat?.finding || diag?.finding || "";
  const summary = cat?.summary || diag?.note || "";
  const diagnosticOnly = Boolean(diag && diag.scored === false);
  const lines = [
    `# ${label} — category report`,
    "",
    `- Project: ${project}`,
    `- Scope: ${audit?.scope || "metadata-only"}`,
    `- Audit: ${audit?.audit_id || "—"} · ${formatWhen(audit?.timestamp || dash.freshness?.timestamp)}`,
    `- Score: ${score == null ? "—" : score}${diagnosticOnly ? " (diagnostic only — not in weighted health score)" : ""}`,
  ];
  if (finding) lines.push(`- Finding: ${finding}`);
  if (summary) lines.push(`- Summary: ${summary}`);
  lines.push(
    "",
    "## Notes",
    "",
    "Category-scoped export from the completed Contoso audit snapshot.",
    "PDF and CSV formats are not wired yet for Report Center.",
    "Top-right Export Report remains the whole-model overview.",
    "",
    "---",
    "Generated locally from the completed audit snapshot. No AI request was made for this export.",
  );
  return lines.join("\n");
}

function setReportCenterStatus(message: string, ok = true) {
  const status = $("mh-rc-status");
  if (!status) return;
  status.hidden = false;
  status.textContent = message;
  status.classList.toggle("mh-rc-status--error", !ok);
}

export function refreshModelHealthDashboard(apiCall: ApiCall): Promise<void> {
  const root = $("health-model");
  if (root && !root.querySelector(".mh-top") && !root.querySelector(".mh-empty")) {
    root.innerHTML = `<div class="mh-loading">Loading local audit…</div>`;
  }
  return apiCall<ModelHealthDashboard>("model_health_dashboard").then((dash) => {
    renderModelHealthDashboard(dash && !dash.empty ? dash : OFFLINE_CONTOSO_DASHBOARD);
  });
}

function downloadCategoryReport(
  apiCall: ApiCall,
  category: string,
  reportId: string,
  bridgeReport: string,
  format: string,
) {
  const dash = lastDashboard || OFFLINE_CONTOSO_DASHBOARD;
  const project = dash.audit?.project_id || "contoso-sales";
  if (format !== "markdown") {
    setReportCenterStatus(`PDF/CSV not available yet for ${category}. Markdown only for now.`, false);
    return;
  }

  const finishLocal = () => {
    const filename = `${project}-${reportId}.md`;
    downloadText(filename, offlineCategoryMarkdown(dash, category), "text/markdown");
    setReportCenterStatus(`Downloaded ${filename}`);
  };

  if (!bridgeReport) {
    finishLocal();
    return;
  }

  apiCall<{ ok?: boolean; filename?: string; content?: string; error?: string; format?: string }>(
    "model_health_export",
    bridgeReport,
    "markdown",
  ).then((res) => {
    if (res?.ok && res.content && res.filename) {
      downloadText(res.filename, res.content, "text/markdown");
      setReportCenterStatus(`Downloaded ${res.filename}`);
      return;
    }
    // Bridge absent or report type unavailable — honest local category markdown, not a fake success.
    finishLocal();
  });
}

export function wireModelHealthExports(apiCall: ApiCall) {
  document.addEventListener("click", (e) => {
    const t = e.target as HTMLElement | null;
    if (!t) return;

    const rcBtn = t.closest?.("[data-rc-report]") as HTMLElement | null;
    if (rcBtn) {
      downloadCategoryReport(
        apiCall,
        rcBtn.getAttribute("data-rc-category") || "",
        rcBtn.getAttribute("data-rc-report") || "category-report",
        rcBtn.getAttribute("data-rc-bridge") || "",
        rcBtn.getAttribute("data-rc-format") || "markdown",
      );
      return;
    }

    if (t.id === "mh-export" || t.closest?.("#mh-export")) {
      const report = ($("mh-report-type") as HTMLSelectElement | null)?.value || "executive";
      const fmt = ($("mh-report-format") as HTMLSelectElement | null)?.value || "markdown";
      const status = $("mh-report-status");
      apiCall<{ ok?: boolean; filename?: string; content?: string; error?: string; format?: string }>(
        "model_health_export",
        report,
        fmt,
      ).then((res) => {
        if (!status) return;
        status.hidden = false;
        if (res?.ok && res.content && res.filename) {
          const mime = res.format === "json" ? "application/json" : "text/markdown";
          downloadText(res.filename, res.content, mime);
          status.textContent = `Downloaded ${res.filename}`;
          return;
        }
        const dash = lastDashboard || OFFLINE_CONTOSO_DASHBOARD;
        const project = dash.audit?.project_id || "contoso-sales";
        if (fmt === "json") {
          const filename = `${project}-${report}.json`;
          downloadText(filename, offlineOverviewJson(dash, report), "application/json");
          status.textContent = `Downloaded ${filename}`;
          return;
        }
        const filename = `${project}-${report}.md`;
        downloadText(filename, offlineOverviewMarkdown(dash, report), "text/markdown");
        status.textContent = `Downloaded ${filename}`;
      });
    }
  });
}
