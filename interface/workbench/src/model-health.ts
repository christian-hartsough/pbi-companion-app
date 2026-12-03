/** Model Health dashboard — Contoso demo instrument panel (spec Rev 2).
 *
 * Local audit payload only. Opening Health never prompts the model;
 * Ask Rune buttons explicitly send category prompts into the chat dock.
 */

export type HealthTabId = "model" | "efficiency";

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

type CategoryMetric = {
  category: string;
  label: string;
  weight: number;
  status: string;
  score?: number | null;
  coverage?: number | null;
  summary?: string;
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

function progressPct(cat: CategoryMetric): number {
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

let lastDashboard: ModelHealthDashboard | null = null;
let askRuneHandler: ((prompt: string) => void) | null = null;

/** Contoso offline seed — mirrors core fixture display values when the shell bridge is absent. */
export const OFFLINE_CONTOSO_DASHBOARD: ModelHealthDashboard = {
  title: "Model Health",
  subtitle:
    "Open Health → understand the issues → Ask Rune for help → approve improvements → watch the score improve.",
  demo_mode: true,
  empty: false,
  freshness: {
    label: "Completed",
    timestamp: "2026-12-02T14:12:00-05:00",
    scope: "metadata-only",
    status: "complete",
    fingerprint: "pbip-meta-contoso-v3",
  },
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
        summary: "Moderate bloat risk · 7 potential unused · 2 duplicate groups",
        progress_label: "70 / 100",
        ask_rune_prompt:
          "Review the bloat findings in this project. Identify safe cleanup opportunities, explain reference and external-consumer risks, and propose a prioritized plan. Do not delete or consolidate anything without my approval.",
      },
      {
        category: "definitions",
        label: "Definitions & documentation",
        weight: 0.25,
        status: "measured",
        score: 80,
        summary: "36 of 45 eligible objects have meaningful descriptions",
        progress_label: "36/45",
        ask_rune_prompt:
          "Help improve documentation coverage. Review the missing or placeholder definitions, prioritize business-facing measures, and draft business and technical descriptions using available evidence. Flag assumptions and show proposed edits for approval.",
      },
      {
        category: "maintenance",
        label: "Maintenance & integrity",
        weight: 0.2,
        status: "measured",
        score: 90,
        summary: "3 confirmed issues · 1 critical · 5 review candidates",
        progress_label: "90 / 100",
        ask_rune_prompt:
          "Review maintenance and integrity findings, starting with confirmed high-impact issues. Explain the risks, propose fixes or validation steps, and preview changes before applying anything.",
      },
      {
        category: "naming",
        label: "Naming consistency",
        weight: 0.15,
        status: "measured",
        score: 95,
        summary: "57 of 60 objects pass active naming Standards",
        progress_label: "57/60",
        ask_rune_prompt:
          "Review naming violations against our active Standards. Propose consistent names, check collisions and dependencies, and show a safe rename plan for approval. If rules are missing, help me establish them first.",
      },
      {
        category: "folders",
        label: "Folder organization",
        weight: 0.15,
        status: "measured",
        score: 85,
        summary: "34 of 40 eligible objects meet folder placement rules",
        progress_label: "34/40",
        ask_rune_prompt:
          "Review folder organization. Suggest logical display-folder groupings, identify unorganized objects and inconsistent folder names, and prepare a folder assignment plan for my approval.",
      },
    ],
    recommendations: [
      {
        recommendation_id: "rec-1",
        category: "maintenance",
        title: "Repair 2 broken references",
        reason: "Confirmed integrity findings block trustworthy calculations.",
        affected_count: 2,
        priority: 1,
        severity: "critical",
        confidence: "confirmed",
        risk: "Low — restore or rewrite references after preview.",
        suggested_next_action: "Ask Rune to propose fixes for approval.",
      },
      {
        recommendation_id: "rec-2",
        category: "definitions",
        title: "Document 9 business-facing measures",
        reason: "Missing or placeholder descriptions on high-visibility measures.",
        affected_count: 9,
        priority: 2,
        severity: "medium",
        confidence: "confirmed",
        risk: "None — documentation only.",
        suggested_next_action: "Ask Rune to draft descriptions for approval.",
      },
      {
        recommendation_id: "rec-3",
        category: "bloat",
        title: "Review 2 duplicate calculation groups",
        reason: "Expression similarity evidence; consolidation is not automatic.",
        affected_count: 4,
        priority: 3,
        severity: "medium",
        confidence: "candidate",
        risk: "Medium — external consumers may still reference aliases.",
        suggested_next_action: "Ask Rune for a safe consolidation plan.",
      },
      {
        recommendation_id: "rec-4",
        category: "folders",
        title: "Organize 6 measures into display folders",
        reason: "Eligible measures sit at the root with no folder assignment.",
        affected_count: 6,
        priority: 4,
        severity: "low",
        confidence: "confirmed",
        risk: "Low — display-folder changes only.",
        suggested_next_action: "Ask Rune for a folder assignment plan.",
      },
      {
        recommendation_id: "rec-5",
        category: "naming",
        title: "Resolve 3 naming inconsistencies",
        reason: "Active Standards naming rules failed on three objects.",
        affected_count: 3,
        priority: 5,
        severity: "low",
        confidence: "confirmed",
        risk: "Medium — renames need dependency and collision checks.",
        suggested_next_action: "Ask Rune for a rename plan with previews.",
      },
    ],
    history: [
      {
        session_id: "session-contoso-prev",
        latest_timestamp: "2026-12-01T11:40:00-05:00",
        overall_score_display: 80,
        coverage: 1,
        note: null,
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
        "Weighted maintenance indicator from local metadata checks. Not a certification of correctness, performance, or security. Candidate findings stay diagnostic unless an explicit review policy scores them.",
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
        "External reports, Excel, APIs, and security rules may be unobserved.",
        "AI Efficiency cost is tracked separately and never folded into this score.",
      ],
    },
  },
};

export function setModelHealthAskRuneHandler(handler: (prompt: string) => void) {
  askRuneHandler = handler;
}

export function renderModelHealthDashboard(dash: ModelHealthDashboard | null) {
  const root = $("health-model");
  if (!root) return;
  lastDashboard = dash;

  if (!dash || dash.empty || !dash.audit) {
    root.innerHTML = `<div class="mh-empty">${esc(dash?.empty_message || "Model health is unavailable right now.")}</div>`;
    return;
  }

  const audit = dash.audit;
  const callouts = audit.callouts || {};
  const score = audit.score_display;
  const band = calloutsValue(callouts, "health_band", "");
  const cats = audit.category_metrics || [];
  const recs = [...(audit.recommendations || [])].sort((a, b) => a.priority - b.priority);
  const history = audit.history || [];
  const method = audit.methodology || {};
  const reportTypes = dash.report_types || [];
  const formats = dash.export_formats || [];

  const freshnessBits = [
    calloutsValue(dash.freshness as Record<string, unknown> | undefined, "scope", audit.scope || "metadata-only"),
    `Last completed ${formatWhen(dash.freshness?.timestamp || audit.timestamp)}`,
    dash.freshness?.status || audit.status || "complete",
  ];

  root.innerHTML = `
    <header class="mh-header">
      <div class="mh-header-copy">
        <h2>${esc(dash.title || "Model Health")}</h2>
        <p class="muted">${esc(dash.subtitle || "")}</p>
      </div>
      <button type="button" class="secondary" id="mh-refresh" title="Reload the local audit snapshot">Refresh</button>
    </header>

    <p class="mh-freshness" id="mh-freshness">
      <span>${esc(freshnessBits.join(" · "))}</span>
      <button type="button" class="mh-info" id="mh-method-toggle" aria-expanded="false" aria-controls="mh-method-panel" title="Scoring methodology">How scoring works</button>
    </p>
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

    <section class="mh-hero" aria-label="Health score">
      <div class="mh-score ${scoreClass(typeof score === "number" ? score : null)}">
        <p class="mh-score-value tabular">${score == null ? "—" : esc(score)}</p>
        <p class="mh-score-band">${score == null ? "Score withheld" : esc(band || "Health score")}</p>
        <p class="mh-score-meta muted">${esc(calloutValue(callouts, "coverage_label"))}</p>
        <p class="mh-score-delta">${esc(calloutValue(callouts, "score_delta_label", "No prior comparable session"))}</p>
      </div>
      <div class="mh-callouts" role="list">
        ${calloutCard("Bloat risk", calloutValue(callouts, "bloat_risk_label"))}
        ${calloutCard("Definition coverage", calloutValue(callouts, "definition_coverage_label"))}
        ${calloutCard("Naming consistency", calloutValue(callouts, "naming_consistency_label"))}
        ${calloutCard("Folder organization", calloutValue(callouts, "folder_organization_label"))}
        ${calloutCard("Maintenance issues", calloutValue(callouts, "maintenance_label"))}
      </div>
    </section>

    <section class="mh-categories" aria-label="Audit categories">
      <h3>Categories</h3>
      <div class="mh-category-list">
        ${cats.map(categoryRow).join("")}
      </div>
    </section>

    <div class="mh-split">
      <section class="mh-actions" aria-label="Recommended actions">
        <h3>Recommended actions</h3>
        ${
          recs.length === 0
            ? `<p class="mh-empty-inline">No supported issues found.</p>`
            : `<ol class="mh-action-list">${recs.map(actionRow).join("")}</ol>`
        }
      </section>
      <section class="mh-history" aria-label="Health history">
        <h3>Health history</h3>
        <ul class="mh-history-list">
          ${history
            .map((row) => {
              const scoreLabel = row.overall_score_display == null ? "—" : String(row.overall_score_display);
              const cov =
                row.coverage == null ? "coverage unknown" : `${Math.round(row.coverage * 100)}% coverage`;
              return `<li>
                <span class="tabular">${esc(scoreLabel)}</span>
                <span>${esc(formatWhen(row.latest_timestamp))} · ${esc(cov)}</span>
                ${row.note ? `<span class="muted">${esc(row.note)}</span>` : ""}
              </li>`;
            })
            .join("")}
        </ul>
      </section>
    </div>

    <section class="mh-reports" aria-label="Report center">
      <h3>Report center</h3>
      <p class="muted">Export from the completed local audit. No AI request and no fresh scan.</p>
      <div class="mh-report-controls">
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
      </div>
      <p class="mh-report-status muted" id="mh-report-status" hidden></p>
    </section>
  `;

  wireDashboardInteractions();
}

function calloutsValue(obj: Record<string, unknown> | undefined, key: string, fallback = ""): string {
  const v = obj?.[key];
  if (v == null || v === "") return fallback;
  return String(v);
}

function calloutCard(title: string, value: string): string {
  return `<article class="mh-callout" role="listitem">
    <h3>${esc(title)}</h3>
    <p>${esc(value)}</p>
  </article>`;
}

function categoryRow(cat: CategoryMetric): string {
  const pct = progressPct(cat);
  const scoreLabel =
    cat.score != null
      ? `${Math.round(cat.score)}`
      : cat.status === "not_configured"
        ? "Not configured"
        : cat.status === "not_available"
          ? "Not available"
          : cat.progress_label || "—";
  const prompt = cat.ask_rune_prompt || "";
  return `<article class="mh-category" data-category="${esc(cat.category)}">
    <div class="mh-category-top">
      <div>
        <h4>${esc(cat.label)}</h4>
        <p class="muted">${esc(cat.summary || "")}</p>
      </div>
      <div class="mh-category-score">
        <span class="tabular">${esc(scoreLabel)}</span>
        <button type="button" class="mh-ask" data-ask-rune="${esc(prompt)}" ${prompt ? "" : "disabled"}>Ask Rune</button>
      </div>
    </div>
    <div class="mh-progress" aria-hidden="true"><span style="width:${pct}%"></span></div>
  </article>`;
}

function actionRow(rec: Recommendation): string {
  return `<li>
    <div class="mh-action-title">
      <strong>${esc(rec.title)}</strong>
      <span class="mh-pill">${esc(rec.severity)} · ${esc(rec.confidence)}</span>
    </div>
    <p>${esc(rec.reason)} · ${esc(rec.affected_count)} objects · ${esc(rec.risk)}</p>
    ${
      rec.suggested_next_action
        ? `<button type="button" class="linkish mh-action-ask" data-ask-category="${esc(rec.category)}">${esc(rec.suggested_next_action)}</button>`
        : ""
    }
  </li>`;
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

  document.querySelectorAll<HTMLButtonElement>("[data-ask-rune]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const prompt = btn.getAttribute("data-ask-rune") || "";
      if (prompt && askRuneHandler) askRuneHandler(prompt);
    });
  });

  document.querySelectorAll<HTMLButtonElement>("[data-ask-category]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const cat = btn.getAttribute("data-ask-category") || "";
      const prompt =
        lastDashboard?.ask_rune_prompts?.[cat] ||
        lastDashboard?.audit?.category_metrics?.find((c) => c.category === cat)?.ask_rune_prompt ||
        "";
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
    "## Recommended actions",
    "",
    ...(audit?.recommendations || []).map(
      (r) => `${r.priority}. ${r.title} — ${r.reason} · ${r.affected_count} objects`,
    ),
    "",
    "---",
    "Generated locally from the completed audit snapshot. No AI request was made for this export.",
  ];
  return lines.join("\n");
}

export function refreshModelHealthDashboard(apiCall: ApiCall): Promise<void> {
  const root = $("health-model");
  if (root && !root.querySelector(".mh-hero") && !root.querySelector(".mh-empty")) {
    root.innerHTML = `<div class="mh-loading">Loading local audit…</div>`;
  }
  return apiCall<ModelHealthDashboard>("model_health_dashboard").then((dash) => {
    // Contoso seed when the shell bridge is absent (History-style offline demo).
    renderModelHealthDashboard(dash && !dash.empty ? dash : OFFLINE_CONTOSO_DASHBOARD);
  });
}

export function wireModelHealthExports(apiCall: ApiCall) {
  document.addEventListener("click", (e) => {
    const t = e.target as HTMLElement | null;
    if (!t) return;
    if (t.id === "mh-refresh" || t.closest?.("#mh-refresh")) {
      refreshModelHealthDashboard(apiCall);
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
        // Offline fallback from the rendered Contoso snapshot.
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
