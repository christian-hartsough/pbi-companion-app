/** Health tab glue + AI Efficiency dashboard (Model Health lives in model-health.ts). */

import { $ } from "./dom";
import {
  apiCall,
  current,
  efficiencyPrefs,
} from "./workbench-runtime";
import { refreshModelHealthDashboard, type HealthTabId } from "./model-health";

export function updateSessionCostLabel(payload?: { label?: string; empty?: boolean; empty_label?: string; visible?: boolean } | null) {
  const node = $("session-cost");
  if (!node) return;
  if (!efficiencyPrefs.showSessionCost || (payload && payload.visible === false)) {
    node.hidden = true;
    return;
  }
  node.hidden = false;
  if (!payload || payload.empty) {
    node.textContent = payload?.empty_label || "Session: —";
    return;
  }
  node.textContent = payload.label || "Session: —";
}

export function syncHealthChatSuggestions(active: boolean) {
  // Health-stage starter only — never auto-submits; user click sends via existing suggestion handler.
  document.querySelectorAll<HTMLElement>(".chat-suggestion--health").forEach((el) => {
    el.hidden = !active;
  });
}

export function selectHealthTab(tab: HealthTabId) {
  document.querySelectorAll<HTMLButtonElement>("[data-health-tab]").forEach((btn) => {
    const id = btn.getAttribute("data-health-tab");
    btn.setAttribute("aria-selected", id === tab ? "true" : "false");
  });
  document.querySelectorAll<HTMLElement>("[data-health-panel]").forEach((panel) => {
    const id = panel.getAttribute("data-health-panel");
    panel.hidden = id !== tab;
  });
  if (tab === "efficiency") refreshEfficiencyDashboard();
  if (tab === "model") refreshModelHealthDashboard(apiCall);
  // Health-stage + Model Health tab only — never on boot/Standards or AI Efficiency.
  syncHealthChatSuggestions(current === "health" && tab === "model");
}

export function fmtTok(value: unknown): string {
  if (value == null) return "Unavailable";
  const n = Number(value);
  if (!Number.isFinite(n)) return "Unavailable";
  return n.toLocaleString();
}

export function refreshEfficiencyDashboard() {
  apiCall<any>("efficiency_dashboard").then((dash) => {
    const empty = $("efficiency-empty");
    const kpis = $("efficiency-kpis");
    const body = $("efficiency-ledger-body");
    const foot = $("efficiency-footer");
    const subtitle = $("efficiency-subtitle");
    if (!dash) {
      if (empty) {
        empty.hidden = false;
        empty.textContent = "No usage recorded yet. AI requests will appear here.";
      }
      if (kpis) kpis.hidden = true;
      return;
    }
    if (subtitle && dash.subtitle) subtitle.textContent = dash.subtitle;
    if (empty) {
      empty.hidden = !dash.empty;
      empty.textContent = dash.empty_message || "No usage recorded yet. AI requests will appear here.";
    }
    if (kpis) kpis.hidden = !!dash.empty;
    const summary = dash.summary || {};
    const costNode = $("kpi-cost");
    const costMeta = $("kpi-cost-meta");
    if (costNode) {
      costNode.textContent =
        summary.calculated_cost != null
          ? "$" + summary.calculated_cost
          : summary.request_count
            ? "Pricing unavailable"
            : "—";
    }
    if (costMeta) {
      const req = summary.request_count ?? 0;
      const cov = summary.coverage || "empty";
      costMeta.textContent = req + " request(s) · coverage: " + cov;
    }
    const input = $("kpi-input");
    if (input) input.textContent = dash.empty ? "—" : fmtTok(summary.input_total_tokens);
    const output = $("kpi-output");
    if (output) output.textContent = dash.empty ? "—" : fmtTok(summary.output_total_tokens);
    const cache = $("kpi-cache");
    if (cache) cache.textContent = dash.empty ? "—" : fmtTok(summary.cache_read_tokens);
    if (body) {
      body.replaceChildren();
      const events = Array.isArray(dash.events) ? dash.events.slice().reverse() : [];
      for (const ev of events.slice(0, 40)) {
        const tr = document.createElement("tr");
        // Verified local/unbilled rows store calculated_cost "0"; billed hybrid/AI shells
        // leave it null — never paint missing cost as $0.
        const cost =
          ev.costs && ev.costs.calculated_cost != null
            ? "$" + ev.costs.calculated_cost
            : "Unavailable";
        const cells = [
          String(ev.timestamp_utc || "—"),
          String(ev.event_kind || "—"),
          String(ev.action || "—"),
          String(ev.status || "—"),
          cost,
        ];
        for (const text of cells) {
          const td = document.createElement("td");
          td.textContent = text;
          tr.appendChild(td);
        }
        body.appendChild(tr);
      }
    }
    if (foot) {
      const exclusions = Array.isArray(dash.known_exclusions) ? dash.known_exclusions.join(" ") : "";
      foot.textContent =
        "Catalog " +
        (dash.catalog_id || "—") +
        " · " +
        (dash.currency || "USD") +
        ". " +
        exclusions;
    }
  });
  apiCall<any>("session_usage_summary").then((s) => updateSessionCostLabel(s));
}

export function syncEfficiencySettingsFromUi() {
  const showUsage = $("setting-show-usage") as HTMLInputElement | null;
  const showCost = $("setting-show-session-cost") as HTMLInputElement | null;
  efficiencyPrefs.showUsageDetails = !showUsage || showUsage.checked;
  efficiencyPrefs.showSessionCost = !showCost || showCost.checked;
  apiCall("efficiency_settings", {
    show_usage_details: efficiencyPrefs.showUsageDetails,
    show_session_cost: efficiencyPrefs.showSessionCost,
  });
  if (!efficiencyPrefs.showSessionCost) {
    updateSessionCostLabel({ visible: false });
    return;
  }
  // Keep the live total when session cost stays enabled — do not blank to "Session: —".
  apiCall<any>("session_usage_summary").then((s) => updateSessionCostLabel(s));
}

export function ingestToolInvocation(detail: Record<string, unknown>) {
  // Forward PR #20 `rune:tool-invocation` into the durable ledger (no invented savings).
  apiCall("record_tool_invocation", detail).then(() => {
    if (!document.getElementById("health-efficiency")?.hidden) refreshEfficiencyDashboard();
    apiCall<any>("session_usage_summary").then((s) => updateSessionCostLabel(s));
  });
}
