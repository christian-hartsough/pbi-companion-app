/** Model stage: Contoso diagram, fields, details strip, relationship drafts. */

import { $ } from "./dom";
import {
  assertDemoWrite,
  current,
  pbiMode,
  selectedProjectId,
  setPose,
  setStatus,
} from "./workbench-runtime";
import { recordHistoryChange } from "./history-ledger";

export type ModelTableId = string;
export type ModelLayoutId = "star" | "left-right" | "top-bottom";
export type ModelFieldKind = "key" | "column" | "measure";
export type ModelField = { name: string; kind: ModelFieldKind };
export type ModelTableInfo = {
  id: ModelTableId;
  label: string;
  kind: "Fact" | "Dim";
  fields: ModelField[];
};

/** Contoso demo tables — field lists intentionally exceed 8 so the node dropdown scrolls. */
const DEMO_MODEL_TABLES: ModelTableInfo[] = [
  {
    id: "fact-sales",
    label: "Fact Sales",
    kind: "Fact",
    fields: [
      { name: "DateKey", kind: "key" },
      { name: "ProductKey", kind: "key" },
      { name: "CustomerKey", kind: "key" },
      { name: "StoreKey", kind: "key" },
      { name: "Amount", kind: "column" },
      { name: "Quantity", kind: "column" },
      { name: "UnitPrice", kind: "column" },
      { name: "DiscountAmount", kind: "column" },
      { name: "SalesOrderLine", kind: "column" },
      { name: "PromotionKey", kind: "key" },
      { name: "Sales Amount", kind: "measure" },
    ],
  },
  {
    id: "dim-date",
    label: "Dim Date",
    kind: "Dim",
    fields: [
      { name: "DateKey", kind: "key" },
      { name: "Date", kind: "column" },
      { name: "Year", kind: "column" },
      { name: "Quarter", kind: "column" },
      { name: "Month", kind: "column" },
      { name: "MonthName", kind: "column" },
      { name: "Week", kind: "column" },
      { name: "DayOfWeek", kind: "column" },
      { name: "IsHoliday", kind: "column" },
      { name: "FiscalYear", kind: "column" },
    ],
  },
  {
    id: "dim-product",
    label: "Dim Product",
    kind: "Dim",
    fields: [
      { name: "ProductKey", kind: "key" },
      { name: "Product Name", kind: "column" },
      { name: "Category", kind: "column" },
      { name: "Subcategory", kind: "column" },
      { name: "Color", kind: "column" },
      { name: "Size", kind: "column" },
      { name: "Brand", kind: "column" },
      { name: "ListPrice", kind: "column" },
      { name: "StandardCost", kind: "column" },
      { name: "ProductSKU", kind: "column" },
    ],
  },
];
/** Visible rows in an open node field list before scrolling. */
const MODEL_FIELD_VISIBLE = 8;
export type ModelEdgeId = string;
export type ModelEdgeInfo = {
  id: ModelEdgeId;
  from: ModelTableId;
  to: ModelTableId;
  fromColumn: string;
  toColumn: string;
  cardinality: string;
  active: boolean;
  crossFilter: string;
};
const DEMO_MODEL_EDGES: ModelEdgeInfo[] = [
  {
    id: "sales-date",
    from: "fact-sales",
    to: "dim-date",
    fromColumn: "DateKey",
    toColumn: "DateKey",
    cardinality: "Many to one (*:1)",
    active: true,
    crossFilter: "Single",
  },
  {
    id: "sales-product",
    from: "fact-sales",
    to: "dim-product",
    fromColumn: "ProductKey",
    toColumn: "ProductKey",
    cardinality: "Many to one (*:1)",
    active: true,
    crossFilter: "Single",
  },
];
let MODEL_TABLES: ModelTableInfo[] = DEMO_MODEL_TABLES.map((t) => ({
  ...t,
  fields: t.fields.map((f) => ({ ...f })),
}));
let MODEL_EDGES: ModelEdgeInfo[] = DEMO_MODEL_EDGES.map((e) => ({ ...e }));

export type ModelFieldRef = { table: ModelTableId; field: string };
export type ModelRelDraft = {
  from: ModelFieldRef;
  to: ModelFieldRef;
  evaluation: string;
};
const DEMO_MODEL_LAYOUTS: Record<ModelLayoutId, Record<string, { x: number; y: number }>> = {
  star: {
    "fact-sales": { x: 50, y: 52 },
    "dim-date": { x: 22, y: 28 },
    "dim-product": { x: 78, y: 28 },
  },
  "left-right": {
    "dim-date": { x: 18, y: 48 },
    "fact-sales": { x: 50, y: 48 },
    "dim-product": { x: 82, y: 48 },
  },
  "top-bottom": {
    "dim-date": { x: 50, y: 18 },
    "fact-sales": { x: 50, y: 48 },
    "dim-product": { x: 50, y: 78 },
  },
};
let MODEL_LAYOUTS: Record<ModelLayoutId, Record<string, { x: number; y: number }>> = {
  star: { ...DEMO_MODEL_LAYOUTS.star },
  "left-right": { ...DEMO_MODEL_LAYOUTS["left-right"] },
  "top-bottom": { ...DEMO_MODEL_LAYOUTS["top-bottom"] },
};
let selectedModelTable: ModelTableId | null = "fact-sales";
let selectedModelEdge: ModelEdgeId | null = null;
let modelLayout: ModelLayoutId = "star";

function layoutPositionsFor(tables: ModelTableInfo[]): Record<ModelLayoutId, Record<string, { x: number; y: number }>> {
  const ids = tables.map((t) => t.id);
  if (ids.every((id) => DEMO_MODEL_LAYOUTS.star[id])) {
    return {
      star: { ...DEMO_MODEL_LAYOUTS.star },
      "left-right": { ...DEMO_MODEL_LAYOUTS["left-right"] },
      "top-bottom": { ...DEMO_MODEL_LAYOUTS["top-bottom"] },
    };
  }
  const star: Record<string, { x: number; y: number }> = {};
  const leftRight: Record<string, { x: number; y: number }> = {};
  const topBottom: Record<string, { x: number; y: number }> = {};
  const facts = tables.filter((t) => t.kind === "Fact");
  const dims = tables.filter((t) => t.kind !== "Fact");
  const hub = facts[0] || tables[0];
  if (hub) {
    star[hub.id] = { x: 50, y: 52 };
    leftRight[hub.id] = { x: 50, y: 48 };
    topBottom[hub.id] = { x: 50, y: 48 };
  }
  const orbit = dims.length ? dims : tables.slice(1);
  orbit.forEach((table, index) => {
    const t = (index + 0.5) / Math.max(orbit.length, 1);
    const angle = Math.PI * 1.2 + t * Math.PI * 1.1;
    star[table.id] = { x: 50 + Math.cos(angle) * 28, y: 48 + Math.sin(angle) * 22 };
    leftRight[table.id] = { x: 18 + (index % 3) * 32, y: 28 + Math.floor(index / 3) * 28 };
    topBottom[table.id] = { x: 22 + (index % 3) * 28, y: 18 + Math.floor(index / 3) * 28 };
  });
  tables.forEach((table, index) => {
    if (!star[table.id]) star[table.id] = { x: 20 + (index % 4) * 20, y: 24 + Math.floor(index / 4) * 22 };
    if (!leftRight[table.id]) leftRight[table.id] = star[table.id];
    if (!topBottom[table.id]) topBottom[table.id] = star[table.id];
  });
  return { star, "left-right": leftRight, "top-bottom": topBottom };
}
export function refreshModelAfterLayout() {
  if (current !== "model") return;
  window.requestAnimationFrame(() => {
    drawModelEdges();
    fitModelCamera();
    updateModelMinimap();
  });
}

export function syncModelFileBanner() {
  const banner = $("model-file-banner");
  if (!banner) return;
  if (pbiMode === "live") {
    banner.hidden = MODEL_TABLES.length === 0;
    banner.textContent = MODEL_TABLES.length
      ? "Live model from Power BI Desktop."
      : "No live model schema yet — open a Desktop model and Refresh.";
    return;
  }
  if (pbiMode === "fake") {
    banner.hidden = false;
    banner.textContent = "Fake Contoso Desktop inventory (offline --pbi fake).";
    return;
  }
  const throwaway = selectedProjectId === "throwaway-model";
  banner.hidden = !throwaway;
  banner.textContent = throwaway
    ? "Contoso demo diagram — Throwaway Model has no live Desktop inventory here. Schema shown is Contoso Sales."
    : "";
}

export function clearModelSelectionIfPresent() {
  document.querySelectorAll(".model-node.is-selected").forEach((n) => n.classList.remove("is-selected"));
  document.querySelectorAll(".model-edge.is-selected, .model-edge.is-related").forEach((n) => {
    n.classList.remove("is-selected");
    n.classList.remove("is-related");
  });
  const strip = $("model-rel-strip");
  if (strip) strip.hidden = true;
}

export function isModelTable(value: string): value is ModelTableId {
  return MODEL_TABLES.some((t) => t.id === value);
}

export function isModelEdge(value: string): value is ModelEdgeId {
  return MODEL_EDGES.some((e) => e.id === value);
}

export function isModelLayout(value: string): value is ModelLayoutId {
  return value === "star" || value === "left-right" || value === "top-bottom";
}

export function tableLabel(id: ModelTableId): string {
  return MODEL_TABLES.find((t) => t.id === id)?.label || id;
}

export function relatedTables(id: ModelTableId): Set<ModelTableId> {
  const related = new Set<ModelTableId>([id]);
  MODEL_EDGES.forEach((edge) => {
    if (edge.from === id) related.add(edge.to);
    if (edge.to === id) related.add(edge.from);
  });
  return related;
}

export function hideRelationshipStrip() {
  const strip = $("model-rel-strip");
  if (strip) strip.hidden = true;
}

export function hideRelationshipPropose() {
  const strip = $("model-rel-propose");
  if (strip) strip.hidden = true;
  modelRelDraft = null;
}

export function fieldRefLabel(ref: ModelFieldRef): string {
  return tableLabel(ref.table) + "[" + ref.field + "]";
}

/** Stub Rune evaluation for a field→field relationship draft (demo). */
export function evaluateRelationshipDraft(from: ModelFieldRef, to: ModelFieldRef): string {
  if (from.table === to.table) {
    return "Same table — Rune would refuse this link.";
  }
  const existing = MODEL_EDGES.find(
    (e) =>
      (e.from === from.table && e.to === to.table && e.fromColumn === from.field && e.toColumn === to.field) ||
      (e.from === to.table && e.to === from.table && e.fromColumn === to.field && e.toColumn === from.field),
  );
  if (existing) return "Already modeled — review the existing edge instead.";
  if (from.field === to.field) return "Matching names — Rune suggests Many-to-one (*:1), Single cross-filter.";
  return "Rune would confirm cardinality after a model peek (stub).";
}

export function showRelationshipPropose(draft: ModelRelDraft) {
  modelRelDraft = draft;
  hideRelationshipStrip();
  selectedModelEdge = null;
  drawModelEdges();
  const strip = $("model-rel-propose");
  const line = $("model-rel-propose-line");
  const evalEl = $("model-rel-propose-eval");
  if (line) line.textContent = fieldRefLabel(draft.from) + " → " + fieldRefLabel(draft.to);
  if (evalEl) evalEl.textContent = draft.evaluation;
  if (strip) strip.hidden = false;
}

export function applyRelationshipDraft() {
  if (!modelRelDraft) return;
  if (!assertDemoWrite("apply relationships")) return;
  const draft = modelRelDraft;
  const title = fieldRefLabel(draft.from) + " → " + fieldRefLabel(draft.to);
  // Demo stub: no schema mutation yet — keep the proposal visible as a toast-style status.
  setStatus("Relationship apply stub · " + title);
  setPose("casting");
  window.setTimeout(() => setPose("idle"), 700);
  recordHistoryChange({
    objectKey: "relationship:" + draft.from.table + "." + draft.from.field + ">" + draft.to.table + "." + draft.to.field,
    title,
    description: "Updated relationship",
    kind: "relationship",
    source: "manual",
    status: "modified",
    diff: `+ ${title}\n  ${draft.evaluation || ""}`.trim(),
    properties: [
      { name: "From", before: "—", after: fieldRefLabel(draft.from) },
      { name: "To", before: "—", after: fieldRefLabel(draft.to) },
    ],
    validation: { tests: "Relationship draft · stub", standards: "Naming · review" },
  });
  document.dispatchEvent(
    new CustomEvent("rune:model-rel-apply", {
      detail: { draft },
    }),
  );
  hideRelationshipPropose();
}

export function cancelRelationshipDraft() {
  document.dispatchEvent(
    new CustomEvent("rune:model-rel-cancel", {
      detail: { draft: modelRelDraft },
    }),
  );
  hideRelationshipPropose();
}

export function renderModelNodeFields() {
  MODEL_TABLES.forEach((table) => {
    const list = document.getElementById("fields-" + table.id);
    if (!list) return;
    list.style.setProperty("--model-field-visible", String(MODEL_FIELD_VISIBLE));
    list.innerHTML = table.fields
      .map((field) => {
        const kindLabel = field.kind === "key" ? "K" : field.kind === "measure" ? "M" : "C";
        return (
          '<li><button type="button" class="model-field" draggable="true" ' +
          'data-table="' +
          table.id +
          '" data-field="' +
          field.name +
          '" data-field-kind="' +
          field.kind +
          '" title="Drag onto another field to propose a relationship">' +
          '<span class="model-field-kind" data-kind="' +
          field.kind +
          '">' +
          kindLabel +
          "</span>" +
          '<span class="model-field-name">' +
          field.name +
          "</span></button></li>"
        );
      })
      .join("");
  });
}

export function setModelNodeOpen(id: ModelTableId, open: boolean) {
  const node = document.getElementById("node-" + id);
  const chevron = node?.querySelector(
    '.model-node-chevron[data-table-expand="' + id + '"]',
  ) as HTMLButtonElement | null;
  const list = document.getElementById("fields-" + id);
  if (!node || !list) return;
  node.classList.toggle("is-open", open);
  if (chevron) {
    chevron.setAttribute("aria-expanded", open ? "true" : "false");
    chevron.title = open ? "Collapse fields" : "Expand fields";
    chevron.setAttribute(
      "aria-label",
      (open ? "Collapse " : "Expand ") + (MODEL_TABLES.find((t) => t.id === id)?.label || id) + " fields",
    );
  }
  list.hidden = !open;
  if (open) modelNodeOpen.add(id);
  else modelNodeOpen.delete(id);
  // Keep edges aligned after height change without moving the node's origin.
  window.requestAnimationFrame(() => drawModelEdges());
}

export function toggleModelNodeOpen(id: ModelTableId) {
  setModelNodeOpen(id, !modelNodeOpen.has(id));
}

export function proposeFieldRelationship(from: ModelFieldRef, to: ModelFieldRef) {
  if (from.table === to.table && from.field === to.field) return;
  const evaluation = evaluateRelationshipDraft(from, to);
  showRelationshipPropose({ from, to, evaluation });
  document.dispatchEvent(
    new CustomEvent("rune:model-rel-propose", {
      detail: { from, to, evaluation },
    }),
  );
}

export function wireModelFieldDrag() {
  const diagram = $("model-diagram");
  if (!diagram) return;

  diagram.addEventListener("dragstart", (e) => {
    const fieldBtn = (e.target as HTMLElement | null)?.closest(".model-field") as HTMLElement | null;
    if (!fieldBtn) return;
    const table = fieldBtn.getAttribute("data-table") || "";
    const field = fieldBtn.getAttribute("data-field") || "";
    if (!isModelTable(table) || !field) {
      e.preventDefault();
      return;
    }
    modelFieldDrag = { table, field };
    fieldBtn.classList.add("is-dragging");
    e.dataTransfer?.setData(
      "application/x-rune-model-field",
      JSON.stringify(modelFieldDrag),
    );
    e.dataTransfer?.setData("text/plain", tableLabel(table) + "[" + field + "]");
    if (e.dataTransfer) e.dataTransfer.effectAllowed = "link";
  });

  diagram.addEventListener("dragend", (e) => {
    const fieldBtn = (e.target as HTMLElement | null)?.closest(".model-field") as HTMLElement | null;
    fieldBtn?.classList.remove("is-dragging");
    document.querySelectorAll(".model-field.is-drop-target").forEach((el) => el.classList.remove("is-drop-target"));
    modelFieldDrag = null;
  });

  diagram.addEventListener("dragover", (e) => {
    const fieldBtn = (e.target as HTMLElement | null)?.closest(".model-field") as HTMLElement | null;
    if (!fieldBtn || !modelFieldDrag) return;
    e.preventDefault();
    if (e.dataTransfer) e.dataTransfer.dropEffect = "link";
    document.querySelectorAll(".model-field.is-drop-target").forEach((el) => el.classList.remove("is-drop-target"));
    fieldBtn.classList.add("is-drop-target");
  });

  diagram.addEventListener("dragleave", (e) => {
    const fieldBtn = (e.target as HTMLElement | null)?.closest(".model-field") as HTMLElement | null;
    fieldBtn?.classList.remove("is-drop-target");
  });

  diagram.addEventListener("drop", (e) => {
    const fieldBtn = (e.target as HTMLElement | null)?.closest(".model-field") as HTMLElement | null;
    if (!fieldBtn) return;
    e.preventDefault();
    fieldBtn.classList.remove("is-drop-target");
    const table = fieldBtn.getAttribute("data-table") || "";
    const field = fieldBtn.getAttribute("data-field") || "";
    if (!isModelTable(table) || !field || !modelFieldDrag) return;
    proposeFieldRelationship(modelFieldDrag, { table, field });
    modelFieldDrag = null;
  });
}

export function fillDetailsStrip(title: string, rows: [string, string][]) {
  const strip = $("model-rel-strip");
  const details = $("model-rel-details");
  const titleEl = $("model-rel-strip-title");
  if (!strip || !details) return;
  if (titleEl) titleEl.textContent = title;
  details.innerHTML = rows
    .map(
      ([label, value]) =>
        "<div><dt>" + label + "</dt><dd>" + value + "</dd></div>",
    )
    .join("");
  strip.hidden = false;
}

export function showRelationshipStrip(edge: ModelEdgeInfo) {
  fillDetailsStrip("Relationship", [
    ["From", tableLabel(edge.from) + "[" + edge.fromColumn + "]"],
    ["To", tableLabel(edge.to) + "[" + edge.toColumn + "]"],
    ["Cardinality", edge.cardinality],
    ["Status", edge.active ? "Active" : "Inactive"],
    ["Cross-filter", edge.crossFilter],
  ]);
}

export function showTableDetailsStrip(id: ModelTableId) {
  const table = MODEL_TABLES.find((t) => t.id === id);
  if (!table) return;
  const related = [...relatedTables(id)]
    .filter((t) => t !== id)
    .map((t) => tableLabel(t))
    .join(", ") || "None";
  const keys = table.fields.filter((f) => f.kind === "key").map((f) => f.name).join(", ") || "—";
  fillDetailsStrip("Table", [
    ["Name", table.label],
    ["Kind", table.kind === "Fact" ? "Fact" : "Dimension"],
    ["Fields", String(table.fields.length)],
    ["Keys", keys],
    ["Related", related],
  ]);
}

export function applyModelLayout(layout: ModelLayoutId) {
  modelLayout = layout;
  const positions = MODEL_LAYOUTS[layout];
  MODEL_TABLES.forEach((table) => {
    const node = document.getElementById("node-" + table.id) as HTMLElement | null;
    const pos = positions[table.id];
    if (!node || !pos) return;
    // Center % from layout → top-left origin so open/close does not jump the block.
    node.style.left = "calc(" + pos.x + "% - " + MODEL_NODE_W / 2 + "px)";
    node.style.top = "calc(" + pos.y + "% - " + MODEL_NODE_H / 2 + "px)";
  });
  drawModelEdges();
}

export function drawModelEdges() {
  const diagram = $("model-diagram");
  const svg = $("model-edges") as SVGSVGElement | null;
  if (!diagram || !svg) return;
  const width = diagram.clientWidth || 1;
  const height = diagram.clientHeight || 1;
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("width", String(width));
  svg.setAttribute("height", String(height));

  const centerOf = (id: ModelTableId) => {
    const pos = MODEL_LAYOUTS[modelLayout][id];
    if (!pos) return { x: 0, y: 0 };
    return { x: (pos.x / 100) * width, y: (pos.y / 100) * height };
  };

  const related = selectedModelTable ? relatedTables(selectedModelTable) : new Set<ModelTableId>();
  const parts: string[] = [];
  MODEL_EDGES.forEach((edge) => {
    const a = centerOf(edge.from);
    const b = centerOf(edge.to);
    const selected = selectedModelEdge === edge.id;
    const lit =
      selected ||
      (!!selectedModelTable &&
        related.has(edge.from) &&
        related.has(edge.to) &&
        (edge.from === selectedModelTable || edge.to === selectedModelTable));
    const cls = selected ? "model-edge is-selected" : lit ? "model-edge is-related" : "model-edge";
    parts.push(
      `<line class="model-edge-hit" data-edge="${edge.id}" x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" />`,
      `<line class="${cls}" data-edge="${edge.id}" x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" />`,
    );
  });
  svg.innerHTML = parts.join("");
}

export function clearModelHighlights() {
  document.querySelectorAll<HTMLButtonElement>(".model-table-list [data-table]").forEach((btn) => {
    btn.classList.remove("is-selected");
  });
  document.querySelectorAll<HTMLElement>(".model-node[data-table]").forEach((node) => {
    node.classList.remove("is-selected", "is-related");
  });
}

export function selectModelTable(id: ModelTableId) {
  selectedModelTable = id;
  selectedModelEdge = null;
  hideRelationshipPropose();
  const related = relatedTables(id);

  clearModelHighlights();
  document.querySelectorAll<HTMLButtonElement>(".model-table-list [data-table]").forEach((btn) => {
    const table = btn.getAttribute("data-table") || "";
    btn.classList.toggle("is-selected", table === id);
  });
  document.querySelectorAll<HTMLElement>(".model-node[data-table]").forEach((node) => {
    const table = node.getAttribute("data-table") || "";
    node.classList.toggle("is-selected", table === id);
    node.classList.toggle("is-related", table !== id && isModelTable(table) && related.has(table));
  });
  showTableDetailsStrip(id);
  drawModelEdges();
  updateModelMinimap();
}

export function selectModelEdge(id: ModelEdgeId) {
  const edge = MODEL_EDGES.find((e) => e.id === id);
  if (!edge) return;
  selectedModelEdge = id;
  selectedModelTable = null;
  clearModelHighlights();
  document.querySelectorAll<HTMLElement>(".model-node[data-table]").forEach((node) => {
    const table = node.getAttribute("data-table") || "";
    const connected = table === edge.from || table === edge.to;
    node.classList.toggle("is-related", connected);
    node.classList.toggle("is-selected", false);
  });
  showRelationshipStrip(edge);
  drawModelEdges();
}

export function clearModelEdgeSelection() {
  selectedModelEdge = null;
  hideRelationshipStrip();
  drawModelEdges();
}

export function filterModelTables(query: string) {
  const q = query.trim().toLowerCase();
  let visible = 0;
  document.querySelectorAll<HTMLLIElement>("#model-table-list > li").forEach((li) => {
    const btn = li.querySelector("button");
    const label = (btn?.textContent || "").toLowerCase();
    const show = !q || label.includes(q);
    li.hidden = !show;
    if (show) visible += 1;
  });
  const empty = $("model-table-empty");
  if (empty) empty.hidden = visible > 0;
}

const MODEL_ZOOM_MIN = 0.45;
const MODEL_ZOOM_MAX = 2.8;
const MODEL_ZOOM_STEP = 1.12;
const MODEL_NODE_W = 168;
const MODEL_NODE_H = 56;

let modelZoom = 1;
let modelPanX = 0;
let modelPanY = 0;
let modelCameraFocused = false;
export let modelRelDraft: ModelRelDraft | null = null;
let modelFieldDrag: ModelFieldRef | null = null;
const modelNodeOpen = new Set<ModelTableId>();

export function modelViewportSize(): { width: number; height: number } {
  const viewport = $("model-viewport");
  return {
    width: viewport?.clientWidth || 1,
    height: viewport?.clientHeight || 1,
  };
}

export function applyModelCamera() {
  const diagram = $("model-diagram");
  if (!diagram) return;
  diagram.style.transform =
    "translate(" + modelPanX + "px, " + modelPanY + "px) scale(" + modelZoom + ")";
  updateModelMinimap();
}

export function clampModelZoom(z: number): number {
  return Math.min(MODEL_ZOOM_MAX, Math.max(MODEL_ZOOM_MIN, z));
}

/** Zoom keeping the given viewport point fixed on the same world coordinate. */
export function zoomModelAt(viewportX: number, viewportY: number, nextZoom: number) {
  const z = clampModelZoom(nextZoom);
  if (z === modelZoom) return;
  const worldX = (viewportX - modelPanX) / modelZoom;
  const worldY = (viewportY - modelPanY) / modelZoom;
  modelZoom = z;
  modelPanX = viewportX - worldX * modelZoom;
  modelPanY = viewportY - worldY * modelZoom;
  modelCameraFocused = Math.abs(modelZoom - 1) > 0.04 || Math.abs(modelPanX) > 2 || Math.abs(modelPanY) > 2;
  applyModelCamera();
}

export function centerModelOnWorld(worldX: number, worldY: number, zoom?: number) {
  const { width, height } = modelViewportSize();
  if (typeof zoom === "number") modelZoom = clampModelZoom(zoom);
  modelPanX = width / 2 - worldX * modelZoom;
  modelPanY = height / 2 - worldY * modelZoom;
  modelCameraFocused = true;
  applyModelCamera();
}

export function modelNodeWorldCenter(id: ModelTableId): { x: number; y: number } {
  const { width, height } = modelViewportSize();
  const positions = MODEL_LAYOUTS[modelLayout];
  const pos = positions[id] || { x: 50, y: 50 };
  return { x: (pos.x / 100) * width, y: (pos.y / 100) * height };
}

export function fitModelCamera() {
  const { width, height } = modelViewportSize();
  if (width < 8 || height < 8) return;
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  MODEL_TABLES.forEach((table) => {
    const c = modelNodeWorldCenter(table.id);
    minX = Math.min(minX, c.x - MODEL_NODE_W / 2);
    maxX = Math.max(maxX, c.x + MODEL_NODE_W / 2);
    minY = Math.min(minY, c.y - MODEL_NODE_H / 2);
    maxY = Math.max(maxY, c.y + MODEL_NODE_H / 2);
  });
  const pad = 36;
  const bw = Math.max(80, maxX - minX + pad * 2);
  const bh = Math.max(80, maxY - minY + pad * 2);
  const scale = clampModelZoom(Math.min(width / bw, height / bh, 1.35));
  const cx = (minX + maxX) / 2;
  const cy = (minY + maxY) / 2;
  modelZoom = scale;
  modelPanX = width / 2 - cx * scale;
  modelPanY = height / 2 - cy * scale;
  modelCameraFocused = false;
  applyModelCamera();
}

export function resetModelCamera() {
  modelZoom = 1;
  modelPanX = 0;
  modelPanY = 0;
  modelCameraFocused = false;
  applyModelCamera();
}

export function updateModelMinimap() {
  const map = $("model-minimap");
  const world = $("model-minimap-world");
  const view = $("model-minimap-view");
  if (!map || !world || !view) return;
  const { width, height } = modelViewportSize();
  const mapW = world.clientWidth || map.clientWidth - 24;
  const mapH = world.clientHeight || map.clientHeight - 16;
  if (mapW < 4 || mapH < 4 || width < 4 || height < 4) return;

  const parts: string[] = [];
  MODEL_TABLES.forEach((table) => {
    const pos = MODEL_LAYOUTS[modelLayout][table.id];
    if (!pos) return;
    const selected = selectedModelTable === table.id;
    parts.push(
      '<span class="model-minimap-node' +
        (selected ? " is-selected" : "") +
        '" style="left:' +
        pos.x +
        "%;top:" +
        pos.y +
        '%"></span>',
    );
  });
  world.innerHTML = parts.join("");

  // Visible viewport rect in world space, mapped into minimap.
  const left = (-modelPanX) / modelZoom;
  const top = (-modelPanY) / modelZoom;
  const right = left + width / modelZoom;
  const bottom = top + height / modelZoom;
  const x = (left / width) * mapW;
  const y = (top / height) * mapH;
  const w = ((right - left) / width) * mapW;
  const h = ((bottom - top) / height) * mapH;
  const insetL = world.offsetLeft || 12;
  const insetT = world.offsetTop || 8;
  view.style.left = insetL + x + "px";
  view.style.top = insetT + y + "px";
  view.style.width = Math.max(10, w) + "px";
  view.style.height = Math.max(10, h) + "px";
}

export function snapCameraFromMinimap(clientX: number, clientY: number) {
  const world = $("model-minimap-world");
  if (!world) return;
  const rect = world.getBoundingClientRect();
  if (rect.width < 4 || rect.height < 4) return;
  const nx = (clientX - rect.left) / rect.width;
  const ny = (clientY - rect.top) / rect.height;
  const { width, height } = modelViewportSize();
  centerModelOnWorld(nx * width, ny * height);
}

export function wireModelStage() {
  const explorer = $("model-explorer");
  const toggle = $("model-explorer-toggle");
  toggle?.addEventListener("click", () => {
    if (!explorer || !toggle) return;
    const collapsed = explorer.classList.toggle("is-collapsed");
    toggle.setAttribute("aria-expanded", collapsed ? "false" : "true");
    toggle.textContent = collapsed ? "Show" : "Collapse";
    toggle.title = collapsed ? "Expand tables" : "Collapse tables";
    window.requestAnimationFrame(() => {
      drawModelEdges();
      updateModelMinimap();
    });
  });

  const search = $("model-table-search") as HTMLInputElement | null;
  search?.addEventListener("input", () => filterModelTables(search.value));

  // Event delegation so live inventory rebuilds keep working.
  $("model-table-list")?.addEventListener("click", (e) => {
    const btn = (e.target as HTMLElement | null)?.closest("button[data-table]") as HTMLButtonElement | null;
    if (!btn) return;
    const table = btn.getAttribute("data-table") || "";
    if (isModelTable(table)) selectModelTable(table);
  });

  $("model-diagram")?.addEventListener("click", (e) => {
    const target = e.target as HTMLElement | null;
    const expand = target?.closest("[data-table-expand]") as HTMLButtonElement | null;
    if (expand) {
      e.stopPropagation();
      const table = expand.getAttribute("data-table-expand") || "";
      if (!isModelTable(table)) return;
      selectModelTable(table);
      toggleModelNodeOpen(table);
      return;
    }
    const selectBtn = target?.closest(".model-node-select[data-table]") as HTMLButtonElement | null;
    if (selectBtn) {
      e.stopPropagation();
      const table = selectBtn.getAttribute("data-table") || "";
      if (!isModelTable(table)) return;
      selectModelTable(table);
    }
  });

  $("model-edges")?.addEventListener("click", (e) => {
    const target = e.target as Element | null;
    const edgeId = target?.getAttribute?.("data-edge") || "";
    if (isModelEdge(edgeId)) {
      e.stopPropagation();
      hideRelationshipPropose();
      selectModelEdge(edgeId);
    }
  });

  $("model-diagram")?.addEventListener("click", (e) => {
    const target = e.target as HTMLElement | null;
    if (target && (target.closest(".model-node") || target.closest("[data-edge]"))) return;
    if (selectedModelEdge) clearModelEdgeSelection();
  });

  $("model-rel-close")?.addEventListener("click", () => {
    clearModelEdgeSelection();
    if (!selectedModelTable && MODEL_TABLES[0]) selectModelTable(MODEL_TABLES[0].id);
  });
  $("model-rel-apply")?.addEventListener("click", () => applyRelationshipDraft());
  $("model-rel-cancel")?.addEventListener("click", () => cancelRelationshipDraft());

  const layout = $("model-layout") as HTMLSelectElement | null;
  layout?.addEventListener("change", () => {
    const value = layout.value;
    if (isModelLayout(value)) {
      applyModelLayout(value);
      fitModelCamera();
    }
  });

  $("model-fit")?.addEventListener("click", () => fitModelCamera());

  const viewport = $("model-viewport");
  viewport?.addEventListener(
    "wheel",
    (e) => {
      const target = e.target as HTMLElement | null;
      // Field-list wheel scrolls the list; zoom only over empty canvas / non-scrollable surface.
      if (target?.closest(".model-node-fields")) return;
      if (target?.closest(".model-minimap")) return;
      e.preventDefault();
      const rect = viewport.getBoundingClientRect();
      const vx = e.clientX - rect.left;
      const vy = e.clientY - rect.top;
      const factor = e.deltaY < 0 ? MODEL_ZOOM_STEP : 1 / MODEL_ZOOM_STEP;
      zoomModelAt(vx, vy, modelZoom * factor);
    },
    { passive: false },
  );

  viewport?.addEventListener("dblclick", (e) => {
    e.preventDefault();
    const target = e.target as HTMLElement | null;
    const node = target?.closest(".model-node") as HTMLElement | null;
    const rect = viewport.getBoundingClientRect();
    if (node) {
      const table = node.getAttribute("data-table") || "";
      if (isModelTable(table)) {
        selectModelTable(table);
        const c = modelNodeWorldCenter(table);
        centerModelOnWorld(c.x, c.y, Math.min(MODEL_ZOOM_MAX, Math.max(1.55, modelZoom * 1.35)));
        return;
      }
    }
    if (modelCameraFocused || modelZoom > 1.05) {
      fitModelCamera();
      return;
    }
    const worldX = (e.clientX - rect.left - modelPanX) / modelZoom;
    const worldY = (e.clientY - rect.top - modelPanY) / modelZoom;
    centerModelOnWorld(worldX, worldY, 1.7);
  });

  // Drag-pan on empty canvas (middle or primary on background).
  let panPointer: number | null = null;
  let panLastX = 0;
  let panLastY = 0;
  viewport?.addEventListener("pointerdown", (e) => {
    const target = e.target as HTMLElement | null;
    if (target?.closest(".model-node") || target?.closest("[data-edge]") || target?.closest(".model-minimap")) {
      return;
    }
    if (e.button !== 0 && e.button !== 1) return;
    panPointer = e.pointerId;
    panLastX = e.clientX;
    panLastY = e.clientY;
    viewport.classList.add("is-panning");
    try {
      window.getSelection()?.removeAllRanges();
    } catch {
      /* ignore */
    }
    viewport.setPointerCapture(e.pointerId);
  });
  viewport?.addEventListener("pointermove", (e) => {
    if (panPointer !== e.pointerId) return;
    modelPanX += e.clientX - panLastX;
    modelPanY += e.clientY - panLastY;
    panLastX = e.clientX;
    panLastY = e.clientY;
    modelCameraFocused = true;
    applyModelCamera();
    try {
      window.getSelection()?.removeAllRanges();
    } catch {
      /* ignore */
    }
  });
  const endPan = (e: PointerEvent) => {
    if (panPointer !== e.pointerId) return;
    panPointer = null;
    viewport?.classList.remove("is-panning");
  };
  viewport?.addEventListener("pointerup", endPan);
  viewport?.addEventListener("pointercancel", endPan);

  $("model-minimap")?.addEventListener("click", (e) => {
    snapCameraFromMinimap(e.clientX, e.clientY);
  });

  renderModelNodeFields();
  wireModelFieldDrag();
  applyModelLayout(modelLayout);
  if (selectedModelTable) selectModelTable(selectedModelTable);
  // Demo default: open Fact Sales fields so the dropdown + scroll affordance is visible.
  if (isModelTable("fact-sales")) setModelNodeOpen("fact-sales", true);
  window.requestAnimationFrame(() => fitModelCamera());

  window.addEventListener("resize", () => {
    if (current === "model") {
      drawModelEdges();
      updateModelMinimap();
    }
  });
  document.addEventListener("rune:stage", ((e: CustomEvent) => {
    if (e.detail && e.detail.stage === "model") {
      window.requestAnimationFrame(() => {
        applyModelLayout(modelLayout);
        if (selectedModelEdge) selectModelEdge(selectedModelEdge);
        else if (selectedModelTable) selectModelTable(selectedModelTable);
        fitModelCamera();
      });
    }
  }) as EventListener);
}

function rebuildModelDomFromActive() {
  const list = $("model-table-list");
  if (list) {
    list.replaceChildren();
    MODEL_TABLES.forEach((table) => {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.dataset.table = table.id;
      btn.textContent = table.label;
      if (table.id === selectedModelTable) btn.classList.add("is-selected");
      li.appendChild(btn);
      list.appendChild(li);
    });
  }
  const empty = $("model-table-empty");
  if (empty) empty.hidden = MODEL_TABLES.length > 0;

  const diagram = $("model-diagram");
  const edges = $("model-edges");
  if (diagram && edges) {
    diagram.querySelectorAll(".model-node").forEach((node) => node.remove());
    MODEL_TABLES.forEach((table) => {
      const node = document.createElement("div");
      node.className = "model-node";
      node.dataset.table = table.id;
      node.id = "node-" + table.id;
      node.innerHTML =
        '<div class="model-node-head" data-table="' +
        table.id +
        '">' +
        '<button type="button" class="model-node-select" data-table="' +
        table.id +
        '" title="' +
        table.label +
        '" aria-label="Select ' +
        table.label +
        '">' +
        '<span class="model-node-kind">' +
        table.kind +
        "</span>" +
        '<span class="model-node-name">' +
        table.label +
        "</span></button>" +
        '<button type="button" class="model-node-chevron" data-table-expand="' +
        table.id +
        '" aria-expanded="false" aria-label="Expand ' +
        table.label +
        ' fields" title="Expand fields"></button></div>' +
        '<ul class="model-node-fields" id="fields-' +
        table.id +
        '" hidden></ul>';
      diagram.appendChild(node);
    });
  }
  renderModelNodeFields();
  wireModelFieldDrag();
  applyModelLayout(modelLayout);
  syncModelFileBanner();
  if (selectedModelTable && isModelTable(selectedModelTable)) selectModelTable(selectedModelTable);
  else if (MODEL_TABLES[0]) selectModelTable(MODEL_TABLES[0].id);
  else {
    selectedModelTable = null;
    clearModelSelectionIfPresent();
    drawModelEdges();
  }
  refreshModelAfterLayout();
}

function normalizeLiveTables(raw: unknown): ModelTableInfo[] {
  if (!Array.isArray(raw)) return [];
  const out: ModelTableInfo[] = [];
  for (const item of raw) {
    if (!item || typeof item !== "object") continue;
    const row = item as Record<string, unknown>;
    const id = String(row.id || row.label || "").trim();
    const label = String(row.label || row.name || id).trim();
    if (!id || !label) continue;
    const kind = row.kind === "Fact" ? "Fact" : "Dim";
    const fieldsRaw = Array.isArray(row.fields) ? row.fields : [];
    const fields: ModelField[] = [];
    for (const f of fieldsRaw) {
      if (!f || typeof f !== "object") continue;
      const fr = f as Record<string, unknown>;
      const name = String(fr.name || "").trim();
      if (!name) continue;
      const k = fr.kind === "key" || fr.kind === "measure" ? fr.kind : "column";
      fields.push({ name, kind: k });
    }
    out.push({ id, label, kind, fields });
  }
  return out;
}

function normalizeLiveEdges(raw: unknown): ModelEdgeInfo[] {
  if (!Array.isArray(raw)) return [];
  const out: ModelEdgeInfo[] = [];
  for (const item of raw) {
    if (!item || typeof item !== "object") continue;
    const row = item as Record<string, unknown>;
    const id = String(row.id || "").trim();
    const from = String(row.from || "").trim();
    const to = String(row.to || "").trim();
    if (!id || !from || !to) continue;
    out.push({
      id,
      from,
      to,
      fromColumn: String(row.fromColumn || ""),
      toColumn: String(row.toColumn || ""),
      cardinality: String(row.cardinality || "Many to one (*:1)"),
      active: row.active !== false,
      crossFilter: String(row.crossFilter || "Single"),
    });
  }
  return out;
}

/** Replace Contoso fixtures with live Desktop inventory (or empty). */
export function applyLiveModelInventory(inv: { tables?: unknown; edges?: unknown }) {
  MODEL_TABLES = normalizeLiveTables(inv.tables);
  MODEL_EDGES = normalizeLiveEdges(inv.edges);
  MODEL_LAYOUTS = layoutPositionsFor(MODEL_TABLES);
  selectedModelTable = MODEL_TABLES[0]?.id || null;
  selectedModelEdge = null;
  rebuildModelDomFromActive();
}

/** Restore Contoso demo diagram fixtures. */
export function resetModelToDemoFixtures() {
  MODEL_TABLES = DEMO_MODEL_TABLES.map((t) => ({
    ...t,
    fields: t.fields.map((f) => ({ ...f })),
  }));
  MODEL_EDGES = DEMO_MODEL_EDGES.map((e) => ({ ...e }));
  MODEL_LAYOUTS = {
    star: { ...DEMO_MODEL_LAYOUTS.star },
    "left-right": { ...DEMO_MODEL_LAYOUTS["left-right"] },
    "top-bottom": { ...DEMO_MODEL_LAYOUTS["top-bottom"] },
  };
  selectedModelTable = "fact-sales";
  selectedModelEdge = null;
  rebuildModelDomFromActive();
  if (isModelTable("fact-sales")) setModelNodeOpen("fact-sales", true);
}
