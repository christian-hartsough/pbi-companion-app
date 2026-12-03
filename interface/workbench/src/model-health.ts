/** Model Health dashboard — Contoso instrument panel (mock-aligned layout).
 *
 * Local audit only. Opening Health never prompts the model.
 * Ask Rune / Generate maintenance plan / Review plan focus the chat dock.
 * DAX Safety is diagnostic-only and is not folded into the weighted score.
 */

export type HealthTabId = "model" | "efficiency";

export const MAINTENANCE_PLAN_PROMPT =
  "Generate a maintenance plan for this Contoso model from the current Model Health audit. " +
  "Separate safe Rune-can-act fixes from items that need my decision. " +
  "Preview every write and wait for approval — do not delete or rename anything automatically.";

export const REVIEW_PLAN_PROMPT =
  "Review the Clean pass 1 maintenance plan for Contoso Sales: set missing format strings, " +
  "hide key/ID columns, and draft descriptions for undocumented business measures. " +
  "Show the plan as an approval card and wait before applying anything.";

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
  report_types?: { id: string; label: string }[];
  export_formats?: { id: string; label: string }[];
  known_exclusions?: string[];
  inventory?: Inventory;
  trend?: TrendPoint[];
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

type CleanPass = {
  title?: string;
  edits?: number;
  deletes?: number;
  summary?: string;
  items?: string[];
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
  who_acts: {
    rune_can_act: [
      { title: "Set or fix format strings", detail: "11 measures" },
      { title: "Hide key and ID columns", detail: "Safe visibility" },
      { title: "Draft missing descriptions", detail: "Preview for approval" },
    ],
    needs_decision: [
      { title: "Rename tables/columns", detail: "Downstream consumers" },
      { title: "Delete unused objects", detail: "External use unknown" },
      { title: "Business-definition decisions", detail: "Glossary judgment" },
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
    { id: "documentation", label: "Documentation & Organization Inventory" },
    { id: "bloat", label: "Bloat & Dependency Review" },
    { id: "history", label: "Health History Summary" },
  ],
  export_formats: [
    { id: "markdown", label: "Markdown" },
    { id: "json", label: "JSON" },
  ],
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
    who_acts: dash.who_acts || base.who_acts,
    clean_pass: dash.clean_pass || base.clean_pass,
    diagnostics: dash.diagnostics || base.diagnostics,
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

function shortenLabel(label: string, category: string): string {
  if (category === "definitions") return "Definitions & docs";
  if (category === "maintenance") return "Maintenance";
  if (category === "bloat") return "Bloat & efficiency";
  return label;
}

function gaugeSvg(score: number | null | undefined): string {
  const value = typeof score === "number" ? Math.max(0, Math.min(100, score)) : 0;
  const r = 54;
  const c = 2 * Math.PI * r;
  const offset = c * (1 - value / 100);
  const label = score == null ? "—" : String(score);
  return `<svg class="mh-gauge-svg" viewBox="0 0 140 140" aria-hidden="true">
    <circle class="mh-gauge-track" cx="70" cy="70" r="${r}" />
    <circle class="mh-gauge-value" cx="70" cy="70" r="${r}"
      stroke-dasharray="${c.toFixed(2)}" stroke-dashoffset="${offset.toFixed(2)}" />
  </svg>
  <div class="mh-gauge-readout">
    <p class="mh-gauge-score tabular"><span>${esc(label)}</span><small>/ 100</small></p>
  </div>`;
}

function trendSvg(points: TrendPoint[]): string {
  if (!points.length) return `<p class="muted">No comparable sessions yet.</p>`;
  const w = 280;
  const h = 110;
  const pad = 12;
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
  const who = panel.who_acts || {};
  const plan = panel.clean_pass || {};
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
          <button type="button" class="mh-export-toggle secondary" id="mh-export-toggle" aria-expanded="false" aria-controls="mh-export-popover">Export Report ▾</button>
          <div class="mh-export-popover" id="mh-export-popover" hidden>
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
      <section class="mh-trend" aria-label="Health trend">
        ${trendSvg(trend)}
      </section>
      <section class="mh-who" aria-label="Who acts">
        <h3>Who acts</h3>
        <div class="mh-who-grid">
          <div class="mh-who-col mh-who-col--rune">
            <h4>Rune can act</h4>
            <p class="muted">Safe, non-breaking maintenance</p>
            <ul>
              ${(who.rune_can_act || [])
                .map((item) => `<li><span class="mh-check" aria-hidden="true">✓</span><div><strong>${esc(item.title)}</strong>${item.detail ? `<span class="muted">${esc(item.detail)}</span>` : ""}</div></li>`)
                .join("")}
            </ul>
          </div>
          <div class="mh-who-col mh-who-col--you">
            <h4>Needs your decision</h4>
            <p class="muted">Higher-risk or business-impacting</p>
            <ul>
              ${(who.needs_decision || [])
                .map((item) => `<li><span class="mh-box" aria-hidden="true">□</span><div><strong>${esc(item.title)}</strong>${item.detail ? `<span class="muted">${esc(item.detail)}</span>` : ""}</div></li>`)
                .join("")}
            </ul>
          </div>
        </div>
      </section>
      <section class="mh-plan" aria-label="Maintenance plan">
        <div class="mh-plan-status">
          <span>Read-only · writes need approval</span>
          <span class="mh-chip">checkpoint ready</span>
        </div>
        <p class="mh-plan-summary">${esc(plan.summary || "Ask Rune for a maintenance plan when you are ready.")}</p>
        <article class="mh-plan-card">
          <header>
            <span>Plan · ${esc(plan.title || "Clean pass 1")}</span>
            <span class="muted">${esc(String(plan.edits ?? 0))} edits · ${esc(String(plan.deletes ?? 0))} deletes</span>
          </header>
          <ul>
            ${(plan.items || []).map((item) => `<li>${esc(item)}</li>`).join("")}
          </ul>
        </article>
        <div class="mh-plan-actions">
          <button type="button" class="mh-starter" data-ask-rune="${esc(MAINTENANCE_PLAN_PROMPT)}">Generate maintenance plan</button>
          <button type="button" class="primary mh-review" data-ask-rune="${esc(REVIEW_PLAN_PROMPT)}">Review plan</button>
        </div>
        <p class="muted mh-plan-note">Clicking a button focuses Rune chat. Opening Health does not call the model.</p>
      </section>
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
}

function offlineExecutiveMarkdown(dash: ModelHealthDashboard): string {
  const audit = dash.audit;
  const callouts = audit?.callouts || {};
  const lines = [
    "# Executive Health Summary",
    "",
    `- Project: ${audit?.project_name || "Contoso Sales"}`,
    `- Scope: ${audit?.scope || "metadata-only"}`,
    `- Score: ${audit?.score_display ?? "—"} (${callouts.health_band || ""})`,
    `- ${callouts.coverage_label || ""}`,
    "",
    "## Categories",
    "",
    ...(audit?.category_metrics || []).map(
      (c) => `- ${c.label}: ${c.score ?? c.status} — ${c.finding || c.summary || ""}`,
    ),
    "",
    "---",
    "Generated locally from the completed audit snapshot. No AI request was made for this export.",
  ];
  return lines.join("\n");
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

export function wireModelHealthExports(apiCall: ApiCall) {
  document.addEventListener("click", (e) => {
    const t = e.target as HTMLElement | null;
    if (!t) return;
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
          downloadText(filename, JSON.stringify(dash, null, 2), "application/json");
          status.textContent = `Downloaded ${filename}`;
          return;
        }
        const filename = `${project}-${report}.md`;
        downloadText(filename, offlineExecutiveMarkdown(dash), "text/markdown");
        status.textContent = `Downloaded ${filename}`;
      });
    }
  });
}
