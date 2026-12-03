/** Canvas Phase 1: center workspace + design dock (local design only; no PBIP writes). */

import {
  ELEMENT_TYPE_LABELS,
  applyElementPatch,
  defaultDesignSpec,
  isPreviewStale,
  newElementId,
  normalizePosition,
  snapToGrid,
  specFingerprint,
  validateDesignSpec,
  type DesignElement,
  type DesignSpec,
  type DesignVersion,
  type ElementType,
  type ImageGenCapability,
  type PositionBox,
} from "./design-spec";
import { buildBlueprintMarkdown, compilePrompt } from "./prompt-compiler";

type WorkspaceTab = "blockout" | "mockup" | "blueprint";
type DesignDockTab = "layout" | "elements" | "style" | "context";

type PersistBridge = {
  load: (fileKey: string) => Promise<{
    spec: DesignSpec | null;
    versions: DesignVersion[];
    capability: ImageGenCapability;
  } | null>;
  save: (fileKey: string, spec: DesignSpec, versions: DesignVersion[]) => Promise<boolean>;
};

type HistoryEntry = { spec: DesignSpec };

const LOCAL_PREFIX = "rune.canvas.v1.";

let persistBridge: PersistBridge | null = null;
let activeFileKey = "default";
let spec: DesignSpec = defaultDesignSpec();
let versions: DesignVersion[] = [];
let dirty = false;
let savedFingerprint = "";
let selectedElementId: string | null = null;
let workspaceTab: WorkspaceTab = "blockout";
let designDockTab: DesignDockTab = "layout";
let capability: ImageGenCapability = {
  available: false,
  reason: "No image-generation provider is configured on this endpoint yet.",
};
let generationPending = false;
let approved = false;
let zoom = 1;
let undoStack: HistoryEntry[] = [];
let redoStack: HistoryEntry[] = [];
let dragState: null | {
  mode: "move" | "resize";
  id: string;
  startX: number;
  startY: number;
  orig: PositionBox;
} = null;
let cropMode = false;
let cropRect: PositionBox | null = null;
let wired = false;

function $(id: string): HTMLElement | null {
  return document.getElementById(id);
}

function cloneSpec(s: DesignSpec): DesignSpec {
  return validateDesignSpec(JSON.parse(JSON.stringify(s)));
}

function pushUndo() {
  undoStack.push({ spec: cloneSpec(spec) });
  if (undoStack.length > 80) undoStack.shift();
  redoStack = [];
}

function markDirty() {
  dirty = true;
  approved = false;
  renderChrome();
  schedulePersist();
}

function currentFingerprint(): string {
  return specFingerprint(spec);
}

function activeVersion(): DesignVersion | null {
  return versions[0] || null;
}

function previewStale(): boolean {
  const v = activeVersion();
  if (!v || v.status !== "ready") return false;
  return isPreviewStale(currentFingerprint(), v.fingerprint);
}

let persistTimer: number | null = null;
function schedulePersist() {
  if (persistTimer != null) window.clearTimeout(persistTimer);
  persistTimer = window.setTimeout(() => {
    persistTimer = null;
    void persistNow();
  }, 200);
}

async function persistNow(): Promise<void> {
  const key = activeFileKey;
  const snapshot = cloneSpec(spec);
  const vers = versions.slice();
  let ok = false;
  if (persistBridge) {
    ok = await persistBridge.save(key, snapshot, vers);
  }
  if (!ok) {
    try {
      localStorage.setItem(
        LOCAL_PREFIX + key,
        JSON.stringify({ spec: snapshot, versions: vers, approved }),
      );
      ok = true;
    } catch {
      ok = false;
    }
  }
  if (ok && key === activeFileKey) {
    dirty = false;
    savedFingerprint = currentFingerprint();
    renderChrome();
  }
}

export function setCanvasPersistBridge(bridge: PersistBridge | null) {
  persistBridge = bridge;
}

export async function loadCanvasForFile(fileKey: string) {
  activeFileKey = (fileKey || "default").trim() || "default";
  undoStack = [];
  redoStack = [];
  selectedElementId = null;
  approved = false;
  generationPending = false;
  cropMode = false;
  cropRect = null;

  let loaded: { spec: DesignSpec | null; versions: DesignVersion[]; capability: ImageGenCapability } | null =
    null;
  if (persistBridge) {
    loaded = await persistBridge.load(activeFileKey);
  }
  if (!loaded) {
    try {
      const raw = localStorage.getItem(LOCAL_PREFIX + activeFileKey);
      if (raw) {
        const parsed = JSON.parse(raw);
        loaded = {
          spec: parsed.spec ? validateDesignSpec(parsed.spec) : null,
          versions: Array.isArray(parsed.versions) ? parsed.versions : [],
          capability,
        };
        approved = !!parsed.approved;
      }
    } catch {
      loaded = null;
    }
  }

  if (loaded?.capability) capability = loaded.capability;
  if (loaded?.spec) {
    spec = validateDesignSpec(loaded.spec);
    versions = Array.isArray(loaded.versions) ? loaded.versions : [];
  } else {
    spec = defaultDesignSpec();
    versions = [];
  }
  dirty = false;
  savedFingerprint = currentFingerprint();
  selectedElementId = spec.elements[0]?.id || null;
  renderAll();
}

function setWorkspaceTab(tab: WorkspaceTab) {
  workspaceTab = tab;
  document.querySelectorAll<HTMLButtonElement>("[data-canvas-tab]").forEach((btn) => {
    const id = btn.getAttribute("data-canvas-tab");
    btn.setAttribute("aria-selected", id === tab ? "true" : "false");
  });
  const blockout = $("canvas-panel-blockout");
  const mockup = $("canvas-panel-mockup");
  const blueprint = $("canvas-panel-blueprint");
  if (blockout) blockout.hidden = tab !== "blockout";
  if (mockup) mockup.hidden = tab !== "mockup";
  if (blueprint) blueprint.hidden = tab !== "blueprint";
  const step = $("canvas-workflow-step");
  if (step) {
    const map: Record<WorkspaceTab, string> = {
      blockout: "Collaborate · blockout layout",
      mockup: "Visualize / Iterate · concept mockup",
      blueprint: "Approve · implementation blueprint",
    };
    step.textContent = map[tab];
  }
  if (tab === "blueprint") renderBlueprint();
  if (tab === "mockup") renderMockup();
  if (tab === "blockout") renderBlockout();
  renderChrome();
}

/** Phase-scoped toolbar: hide actions that don't apply on the active tab. */
function applyPhaseToolbar(tab: WorkspaceTab) {
  document.querySelectorAll<HTMLElement>("[data-canvas-phases]").forEach((el) => {
    const phases = (el.getAttribute("data-canvas-phases") || "")
      .split(",")
      .map((p) => p.trim())
      .filter(Boolean);
    const onPhase = phases.includes(tab);
    el.hidden = !onPhase;
    if (!onPhase) {
      if (el instanceof HTMLButtonElement) el.disabled = true;
      if (el instanceof HTMLDetailsElement) el.open = false;
    }
  });
}

function setDesignDockTab(tab: DesignDockTab) {
  designDockTab = tab;
  document.querySelectorAll<HTMLButtonElement>("[data-canvas-dock-tab]").forEach((btn) => {
    const id = btn.getAttribute("data-canvas-dock-tab");
    btn.setAttribute("aria-selected", id === tab ? "true" : "false");
  });
  (["layout", "elements", "style", "context"] as DesignDockTab[]).forEach((id) => {
    const panel = $(`canvas-dock-${id}`);
    if (panel) panel.hidden = id !== tab;
  });
}

function renderChrome() {
  applyPhaseToolbar(workspaceTab);

  const title = $("canvas-design-title") as HTMLInputElement | null;
  if (title && document.activeElement !== title) title.value = spec.dashboard.title;

  const status = $("canvas-save-status");
  if (status) {
    const stale = previewStale();
    let label = dirty ? "Unsaved" : "Saved";
    if (approved) label = "Approved";
    if (generationPending) label = "Generating…";
    else if (stale) label = dirty ? "Unsaved · stale mockup" : "Saved · stale mockup";
    status.textContent = label;
    status.dataset.state = generationPending
      ? "pending"
      : approved
        ? "approved"
        : dirty
          ? "dirty"
          : stale
            ? "stale"
            : "saved";
  }

  // Blockout: Undo/Redo for local layout edits.
  const undoBtn = $("canvas-undo") as HTMLButtonElement | null;
  const redoBtn = $("canvas-redo") as HTMLButtonElement | null;
  if (undoBtn && workspaceTab === "blockout") {
    const empty = undoStack.length === 0;
    undoBtn.disabled = empty;
    undoBtn.title = empty ? "Nothing to undo on this blockout" : "Undo layout edit";
  }
  if (redoBtn && workspaceTab === "blockout") {
    const empty = redoStack.length === 0;
    redoBtn.disabled = empty;
    redoBtn.title = empty ? "Nothing to redo on this blockout" : "Redo layout edit";
  }

  // Mockup: Generate/Regenerate — never a silent no-op.
  const genBtn = $("canvas-generate") as HTMLButtonElement | null;
  if (genBtn && workspaceTab === "mockup") {
    genBtn.textContent = versions.some((v) => v.status === "ready") ? "Regenerate" : "Generate";
    if (generationPending) {
      genBtn.disabled = true;
      genBtn.title = "Generation already in progress";
    } else if (!capability.available) {
      genBtn.disabled = true;
      genBtn.title = capability.reason;
    } else {
      genBtn.disabled = false;
      genBtn.title = "Generate concept mockup from the current design spec";
    }
  }

  // Blueprint: Lock & approve when not already locked.
  const approveBtn = $("canvas-approve") as HTMLButtonElement | null;
  if (approveBtn && workspaceTab === "blueprint") {
    approveBtn.textContent = approved ? "Approved" : "Lock & approve";
    approveBtn.classList.toggle("is-approved", approved);
    if (approved) {
      approveBtn.disabled = true;
      approveBtn.title = "Design already locked for approve — Build/Verify stay deferred";
    } else {
      approveBtn.disabled = false;
      approveBtn.title = "Lock this design and keep the Blueprint as the approved plan";
    }
  }

  const fitBtn = $("canvas-zoom-fit") as HTMLButtonElement | null;
  if (fitBtn && !fitBtn.hidden) {
    fitBtn.disabled = false;
    fitBtn.title =
      workspaceTab === "blockout"
        ? "Fit blockout to view"
        : workspaceTab === "mockup"
          ? "Fit mockup to view"
          : "Fit blueprint sheet to view";
  }

  const promptBtn = $("canvas-inspect-prompt") as HTMLButtonElement | null;
  if (promptBtn && !promptBtn.hidden) {
    promptBtn.disabled = false;
    promptBtn.title =
      workspaceTab === "blockout"
        ? "Preview the compiled prompt (no API call)"
        : "Inspect the compiled generation prompt (no API call)";
  }

  const exportDetails = $("canvas-export-menu") as HTMLDetailsElement | null;
  if (exportDetails && workspaceTab === "blueprint") {
    exportDetails.hidden = false;
  }

  // Capability gate only matters where Generate lives (Mockup).
  const gate = $("canvas-capability-gate");
  if (gate) {
    const showGate = workspaceTab === "mockup" && !capability.available;
    gate.hidden = !showGate;
    gate.textContent = showGate
      ? `Provider capability: ${capability.reason} Local blockout, prompt compile, Blueprint, and export still work — no fake image agent.`
      : "";
  }

  const staleBanner = $("canvas-stale-banner");
  if (staleBanner) {
    staleBanner.hidden = !(workspaceTab === "mockup" && previewStale());
  }

  renderVersionStrip();
}

function renderVersionStrip() {
  const strip = $("canvas-version-strip");
  if (!strip) return;
  // Versions / compare belong on Mockup only.
  if (workspaceTab !== "mockup") {
    strip.hidden = true;
    strip.innerHTML = "";
    return;
  }
  strip.hidden = false;
  if (!versions.length) {
    strip.innerHTML = `<span class="canvas-version-empty">No generations yet</span>`;
    return;
  }
  strip.innerHTML = versions
    .slice(0, 8)
    .map((v, i) => {
      const active = i === 0 ? " is-active" : "";
      return `<button type="button" class="canvas-version-chip${active}" data-canvas-version="${escapeAttr(v.id)}" title="${escapeAttr(v.status)}">${escapeHtml(v.id)} · ${escapeHtml(v.status)}</button>`;
    })
    .join("");
}

function renderBlockout() {
  const surface = $("canvas-blockout-surface");
  if (!surface) return;
  const gridOn = spec.canvas.grid_enabled;
  surface.classList.toggle("has-grid", gridOn);
  surface.style.setProperty("--canvas-zoom", String(zoom));
  surface.innerHTML = "";
  const stage = document.createElement("div");
  stage.className = "canvas-blockout-stage";
  stage.style.aspectRatio = `${spec.canvas.width} / ${spec.canvas.height}`;
  for (const el of spec.elements) {
    if (!el.position) continue;
    const node = document.createElement("div");
    node.className =
      "canvas-block" +
      (el.id === selectedElementId ? " is-selected" : "") +
      (el.locked ? " is-locked" : "");
    node.dataset.elementId = el.id;
    node.style.left = `${el.position.x * 100}%`;
    node.style.top = `${el.position.y * 100}%`;
    node.style.width = `${el.position.width * 100}%`;
    node.style.height = `${el.position.height * 100}%`;
    node.innerHTML =
      `<span class="canvas-block-type">${escapeHtml(ELEMENT_TYPE_LABELS[el.type] || el.type)}</span>` +
      `<span class="canvas-block-title">${escapeHtml(el.title)}</span>` +
      (el.locked ? `<span class="canvas-block-lock" aria-label="Locked">locked</span>` : "") +
      `<span class="canvas-block-handle" data-resize="1"></span>`;
    stage.appendChild(node);
  }
  surface.appendChild(stage);
}

function renderMockup() {
  const frame = $("canvas-mockup-frame");
  const label = $("canvas-mockup-label");
  const err = $("canvas-mockup-error");
  if (!frame) return;
  const v = activeVersion();
  if (label) label.hidden = false;
  if (generationPending) {
    frame.innerHTML =
      (v?.image_data_url
        ? `<img class="canvas-mockup-img is-dim" src="${escapeAttr(v.image_data_url)}" alt="Previous concept mockup">`
        : `<div class="canvas-mockup-placeholder">Waiting for provider…</div>`) +
      `<div class="canvas-mockup-progress" role="status">Generating concept mockup…</div>`;
  } else if (v?.status === "ready" && v.image_data_url) {
    frame.innerHTML = `<img class="canvas-mockup-img" src="${escapeAttr(v.image_data_url)}" alt="Concept mockup">`;
  } else if (v?.status === "failed") {
    frame.innerHTML = `<div class="canvas-mockup-placeholder">Previous settings retained. Generation did not run.</div>`;
  } else {
    frame.innerHTML = `<div class="canvas-mockup-placeholder">No mockup yet — collaborate on the blockout, then Generate when a provider is available. Wireframe export still works locally.</div>`;
  }
  if (err) {
    if (v?.status === "failed" && v.error) {
      err.hidden = false;
      err.textContent = v.error;
    } else {
      err.hidden = true;
      err.textContent = "";
    }
  }
}

function renderBlueprint() {
  const out = $("canvas-blueprint-body");
  if (!out) return;
  const md = buildBlueprintMarkdown(spec);
  out.textContent = md;
  const approvedNote = $("canvas-blueprint-approved");
  if (approvedNote) {
    approvedNote.hidden = !approved;
  }
}

function renderDockForms() {
  const setVal = (id: string, value: string | number | boolean) => {
    const el = $(id) as HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement | null;
    if (!el || document.activeElement === el) return;
    if (el instanceof HTMLInputElement && el.type === "checkbox") {
      el.checked = !!value;
    } else {
      el.value = String(value);
    }
  };
  setVal("canvas-cfg-width", spec.canvas.width);
  setVal("canvas-cfg-height", spec.canvas.height);
  setVal("canvas-cfg-density", spec.canvas.density);
  setVal("canvas-cfg-grid", spec.canvas.grid_enabled);
  setVal("canvas-cfg-snap", spec.canvas.snap_to_grid);
  setVal("canvas-cfg-margins", spec.canvas.margins);
  setVal("canvas-cfg-spacing", spec.canvas.spacing);
  setVal("canvas-cfg-template", spec.canvas.layout_template);
  setVal("canvas-cfg-nav", spec.canvas.navigation_placement);
  setVal("canvas-cfg-theme", spec.style.theme);
  setVal("canvas-cfg-palette", spec.style.palette.join(", "));
  setVal("canvas-cfg-font", spec.style.font);
  setVal("canvas-cfg-radius", spec.style.corner_radius);
  setVal("canvas-cfg-borders", spec.style.borders);
  setVal("canvas-cfg-shadows", spec.style.shadows);
  setVal("canvas-cfg-freedom", spec.generation.creative_freedom);
  setVal("canvas-cfg-data-policy", spec.generation.data_policy);
  setVal("canvas-cfg-title", spec.dashboard.title);
  setVal("canvas-cfg-audience", spec.dashboard.audience);
  setVal("canvas-cfg-objective", spec.dashboard.objective);
  setVal("canvas-cfg-subject", spec.dashboard.business_subject);
  setVal("canvas-cfg-extra", spec.dashboard.additional_instructions);

  const list = $("canvas-elements-list");
  if (list) {
    list.innerHTML = spec.elements
      .map((el) => {
        const sel = el.id === selectedElementId ? " is-selected" : "";
        return (
          `<li class="canvas-element-row${sel}" data-select-element="${escapeAttr(el.id)}">` +
          `<button type="button" class="canvas-element-pick" data-select-element="${escapeAttr(el.id)}">` +
          `<span class="canvas-element-kind">${escapeHtml(ELEMENT_TYPE_LABELS[el.type])}</span>` +
          `<strong>${escapeHtml(el.title)}</strong>` +
          (el.locked ? ` <span class="muted">locked</span>` : "") +
          `</button></li>`
        );
      })
      .join("");
  }

  const selected = spec.elements.find((e) => e.id === selectedElementId) || null;
  const detail = $("canvas-element-detail");
  if (detail) {
    if (!selected) {
      detail.innerHTML = `<p class="muted">Select an element to edit title, type, purpose, and locks.</p>`;
    } else {
      detail.innerHTML =
        `<label class="canvas-field">Title<input id="canvas-el-title" value="${escapeAttr(selected.title)}"></label>` +
        `<label class="canvas-field">Type<select id="canvas-el-type">${Object.entries(ELEMENT_TYPE_LABELS)
          .map(
            ([k, label]) =>
              `<option value="${k}"${k === selected.type ? " selected" : ""}>${escapeHtml(label)}</option>`,
          )
          .join("")}</select></label>` +
        `<label class="canvas-field">Purpose<input id="canvas-el-purpose" value="${escapeAttr(selected.purpose)}"></label>` +
        `<label class="canvas-field">Measures<input id="canvas-el-measures" value="${escapeAttr(selected.measure_refs.join(", "))}"></label>` +
        `<label class="canvas-field">Dimensions<input id="canvas-el-dims" value="${escapeAttr(selected.dimension_refs.join(", "))}"></label>` +
        `<label class="canvas-check"><input type="checkbox" id="canvas-el-locked"${selected.locked ? " checked" : ""}> Locked (preserve in collaborate / AI proposals)</label>` +
        `<div class="canvas-el-actions">` +
        `<button type="button" id="canvas-el-ref">Attach to chat</button>` +
        `<button type="button" id="canvas-el-delete" class="danger"${selected.locked ? " disabled" : ""}>Delete</button>` +
        `</div>`;
      wireElementDetail(selected.id);
    }
  }
}

function wireElementDetail(elementId: string) {
  const applyField = () => {
    const el = spec.elements.find((e) => e.id === elementId);
    if (!el) return;
    pushUndo();
    const title = ($("canvas-el-title") as HTMLInputElement | null)?.value || el.title;
    const type = (($("canvas-el-type") as HTMLSelectElement | null)?.value || el.type) as ElementType;
    const purpose = ($("canvas-el-purpose") as HTMLInputElement | null)?.value || "";
    const measures = (($("canvas-el-measures") as HTMLInputElement | null)?.value || "")
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const dims = (($("canvas-el-dims") as HTMLInputElement | null)?.value || "")
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const locked = !!($("canvas-el-locked") as HTMLInputElement | null)?.checked;
    spec = validateDesignSpec({
      ...spec,
      elements: spec.elements.map((e) =>
        e.id === elementId
          ? { ...e, title, type, purpose, measure_refs: measures, dimension_refs: dims, locked }
          : e,
      ),
    });
    markDirty();
    renderAll();
  };
  ["canvas-el-title", "canvas-el-type", "canvas-el-purpose", "canvas-el-measures", "canvas-el-dims", "canvas-el-locked"].forEach(
    (id) => {
      $(id)?.addEventListener("change", applyField);
    },
  );
  $("canvas-el-delete")?.addEventListener("click", () => {
    try {
      pushUndo();
      spec = applyElementPatch(spec, elementId, { delete: true });
      selectedElementId = spec.elements[0]?.id || null;
      markDirty();
      renderAll();
    } catch (err) {
      setStatusBanner(String((err as Error).message || err));
    }
  });
  $("canvas-el-ref")?.addEventListener("click", () => attachElementToChat(elementId));
}

function renderPromptInspect() {
  const panel = $("canvas-prompt-body");
  if (!panel) return;
  panel.textContent = compilePrompt(spec);
}

function renderAll() {
  renderChrome();
  renderDockForms();
  renderPromptInspect();
  if (workspaceTab === "blockout") renderBlockout();
  else if (workspaceTab === "mockup") renderMockup();
  else renderBlueprint();
}

function setStatusBanner(msg: string) {
  const el = $("canvas-status-banner");
  if (!el) return;
  el.hidden = !msg;
  el.textContent = msg;
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function escapeAttr(value: string): string {
  return escapeHtml(value);
}

function selectElement(id: string | null) {
  selectedElementId = id;
  renderAll();
}

function addElement(type: ElementType = "kpi_card") {
  pushUndo();
  const id = newElementId(type, spec.elements);
  const el: DesignElement = {
    id,
    type,
    title: ELEMENT_TYPE_LABELS[type],
    purpose: "",
    measure_refs: [],
    dimension_refs: [],
    position: normalizePosition({ x: 0.1, y: 0.1, width: 0.3, height: 0.2 }),
    locked: false,
    priority: spec.elements.length + 1,
  };
  spec = validateDesignSpec({ ...spec, elements: [...spec.elements, el] });
  selectedElementId = id;
  markDirty();
  renderAll();
}

function undo() {
  const prev = undoStack.pop();
  if (!prev) return;
  redoStack.push({ spec: cloneSpec(spec) });
  spec = cloneSpec(prev.spec);
  markDirty();
  renderAll();
}

function redo() {
  const next = redoStack.pop();
  if (!next) return;
  undoStack.push({ spec: cloneSpec(spec) });
  spec = cloneSpec(next.spec);
  markDirty();
  renderAll();
}

async function refreshCapability() {
  const api = (window as any).pywebview && (window as any).pywebview.api;
  if (api && typeof api.image_generation_capabilities === "function") {
    try {
      const result = await Promise.resolve(api.image_generation_capabilities());
      if (result && typeof result === "object") {
        capability = {
          available: !!result.available,
          supports_edit: !!result.supports_edit,
          supports_cancel: !!result.supports_cancel,
          reason: String(result.reason || capability.reason),
          provider: result.provider ?? null,
          model: result.model ?? null,
        };
      }
    } catch {
      /* keep prior */
    }
  }
  renderChrome();
}

async function requestGenerate() {
  if (generationPending) return;
  await refreshCapability();
  const prompt = compilePrompt(spec);
  const fingerprint = currentFingerprint();
  const id = `v${versions.length + 1}-${Date.now().toString(36)}`;
  generationPending = true;
  const pending: DesignVersion = {
    id,
    parent_id: activeVersion()?.id || null,
    created_at: new Date().toISOString(),
    status: "pending",
    fingerprint,
    prompt,
    image_asset_id: null,
    image_data_url: activeVersion()?.image_data_url || null,
    provider: capability.provider || null,
    model: capability.model || null,
    cost_unknown: true,
  };
  versions = [pending, ...versions].slice(0, 50);
  setWorkspaceTab("mockup");
  renderAll();

  // Explicit Generate only — never auto. No second agent. Gate when capability missing.
  if (!capability.available) {
    pending.status = "failed";
    pending.error = capability.reason;
    versions = [pending, ...versions.slice(1)];
    generationPending = false;
    schedulePersist();
    renderAll();
    setStatusBanner(capability.reason);
    return;
  }

  const api = (window as any).pywebview && (window as any).pywebview.api;
  if (!api || typeof api.image_generate !== "function") {
    pending.status = "failed";
    pending.error = "Image generate bridge is not exposed on this shell.";
    versions = [pending, ...versions.slice(1)];
    generationPending = false;
    schedulePersist();
    renderAll();
    return;
  }

  try {
    const result = await Promise.resolve(
      api.image_generate({
        prompt,
        fingerprint,
        design_id: spec.design_id,
        width: spec.canvas.width,
        height: spec.canvas.height,
      }),
    );
    if (result && result.ok && result.image_data_url) {
      pending.status = "ready";
      pending.image_data_url = String(result.image_data_url);
      pending.image_asset_id = result.asset_id || null;
      pending.provider = result.provider || pending.provider;
      pending.model = result.model || pending.model;
      pending.error = null;
    } else {
      pending.status = "failed";
      pending.error = String(result?.reason || result?.error || "Generation failed");
    }
  } catch (err) {
    pending.status = "failed";
    pending.error = String((err as Error).message || err);
  }
  versions = [pending, ...versions.slice(1)];
  generationPending = false;
  schedulePersist();
  renderAll();
}

function approveDesign() {
  approved = true;
  dirty = true;
  setWorkspaceTab("blueprint");
  schedulePersist();
  renderAll();
  setStatusBanner("Design locked for approve. Blueprint is ready — Build/Verify (Power BI writes) stay deferred.");
}

function exportSpecJson() {
  const blob = new Blob([JSON.stringify(spec, null, 2)], { type: "application/json" });
  downloadBlob(blob, `${spec.design_id || "design"}.json`);
}

function exportBlueprint() {
  const blob = new Blob([buildBlueprintMarkdown(spec)], { type: "text/markdown" });
  downloadBlob(blob, `${spec.design_id || "design"}-blueprint.md`);
}

function exportWireframePng() {
  const width = 960;
  const height = Math.round((width * spec.canvas.height) / spec.canvas.width);
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const styles = getComputedStyle(document.documentElement);
  const panel = styles.getPropertyValue("--rune-panel").trim() || "#141c28";
  const ink = styles.getPropertyValue("--rune-ink").trim() || "#e8eef5";
  const muted = styles.getPropertyValue("--rune-ink-muted").trim() || "#8b9aab";
  const accent = styles.getPropertyValue("--rune-accent").trim() || "#33e6ff";
  const hair = styles.getPropertyValue("--rune-hairline").trim() || "rgba(232,238,245,0.1)";
  ctx.fillStyle = panel;
  ctx.fillRect(0, 0, width, height);
  ctx.strokeStyle = hair;
  ctx.strokeRect(0.5, 0.5, width - 1, height - 1);
  for (const el of spec.elements) {
    if (!el.position) continue;
    const x = el.position.x * width;
    const y = el.position.y * height;
    const w = el.position.width * width;
    const h = el.position.height * height;
    ctx.strokeStyle = accent;
    ctx.lineWidth = 1.5;
    ctx.strokeRect(x, y, w, h);
    ctx.fillStyle = muted;
    ctx.font = "12px Segoe UI, sans-serif";
    ctx.fillText(el.title, x + 8, y + 18);
    ctx.fillStyle = ink;
    ctx.font = "11px Segoe UI, sans-serif";
    ctx.fillText(ELEMENT_TYPE_LABELS[el.type], x + 8, y + 34);
  }
  ctx.fillStyle = muted;
  ctx.font = "11px Segoe UI, sans-serif";
  ctx.fillText("Concept wireframe · illustrative · no app chrome", 12, height - 12);
  canvas.toBlob((blob) => {
    if (blob) downloadBlob(blob, `${spec.design_id || "design"}-wireframe.png`);
  });
}

function exportMockupPng() {
  const v = activeVersion();
  if (!v?.image_data_url) {
    // Honest fallback: Export PNG is mockup-first; say so before wireframe.
    setStatusBanner("No mockup yet — exporting wireframe");
    exportWireframePng();
    return;
  }
  setStatusBanner("");
  const a = document.createElement("a");
  a.href = v.image_data_url;
  a.download = `${spec.design_id || "design"}-mockup.png`;
  a.click();
}

function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function attachElementToChat(elementId: string) {
  const el = spec.elements.find((e) => e.id === elementId);
  if (!el) return;
  const meta = {
    kind: "canvas-element",
    design_id: spec.design_id,
    element_id: el.id,
    title: el.title,
    type: el.type,
    position: el.position,
    version_id: activeVersion()?.id || null,
  };
  const draft = $("composer") as HTMLTextAreaElement | null;
  const snippet = `Regarding Canvas element ${el.id} (“${el.title}”, ${el.type}): `;
  if (draft) {
    draft.value = (draft.value ? draft.value + "\n" : "") + snippet;
    draft.focus();
  }
  document.dispatchEvent(
    new CustomEvent("rune:canvas-attach", {
      detail: { ...meta, crop: cropRect, text: snippet },
    }),
  );
  setStatusBanner(`Attached ${el.id} metadata to chat context (no API call).`);
}

function attachCropToChat() {
  if (!cropRect) {
    setStatusBanner("Draw a crop region on the mockup first.");
    return;
  }
  const meta = {
    kind: "canvas-crop",
    design_id: spec.design_id,
    version_id: activeVersion()?.id || null,
    region: cropRect,
  };
  document.dispatchEvent(new CustomEvent("rune:canvas-attach", { detail: meta }));
  const draft = $("composer") as HTMLTextAreaElement | null;
  const snippet = `Regarding Canvas crop on version ${meta.version_id || "none"} ` +
    `(x=${cropRect.x.toFixed(2)}, y=${cropRect.y.toFixed(2)}, w=${cropRect.width.toFixed(2)}, h=${cropRect.height.toFixed(2)}): `;
  if (draft) {
    draft.value = (draft.value ? draft.value + "\n" : "") + snippet;
    draft.focus();
  }
  setStatusBanner("Crop metadata attached to chat (local only).");
}

function pointerToNorm(ev: PointerEvent, stage: HTMLElement): { x: number; y: number } {
  const rect = stage.getBoundingClientRect();
  return {
    x: clamp((ev.clientX - rect.left) / rect.width),
    y: clamp((ev.clientY - rect.top) / rect.height),
  };
}

function clamp(n: number): number {
  return Math.max(0, Math.min(1, n));
}

function onBlockPointerDown(ev: PointerEvent) {
  if (workspaceTab !== "blockout") return;
  const target = ev.target as HTMLElement | null;
  if (!target) return;
  const block = target.closest(".canvas-block") as HTMLElement | null;
  const stage = $("canvas-blockout-surface")?.querySelector(".canvas-blockout-stage") as HTMLElement | null;
  if (!block || !stage) return;
  const id = block.dataset.elementId;
  if (!id) return;
  const el = spec.elements.find((e) => e.id === id);
  if (!el?.position) return;
  selectElement(id);
  if (el.locked) {
    setStatusBanner("Locked block — unlock in Elements to move or resize.");
    return;
  }
  const mode = target.closest("[data-resize]") ? "resize" : "move";
  dragState = {
    mode,
    id,
    startX: ev.clientX,
    startY: ev.clientY,
    orig: { ...el.position },
  };
  pushUndo();
  stage.setPointerCapture(ev.pointerId);
  ev.preventDefault();
}

function onBlockPointerMove(ev: PointerEvent) {
  if (!dragState) return;
  const stage = $("canvas-blockout-surface")?.querySelector(".canvas-blockout-stage") as HTMLElement | null;
  if (!stage) return;
  const rect = stage.getBoundingClientRect();
  const dx = (ev.clientX - dragState.startX) / rect.width;
  const dy = (ev.clientY - dragState.startY) / rect.height;
  const grid = spec.canvas.grid_size;
  const snap = spec.canvas.snap_to_grid;
  let next: PositionBox;
  if (dragState.mode === "move") {
    next = normalizePosition({
      x: snapToGrid(dragState.orig.x + dx, grid, snap),
      y: snapToGrid(dragState.orig.y + dy, grid, snap),
      width: dragState.orig.width,
      height: dragState.orig.height,
    })!;
  } else {
    next = normalizePosition({
      x: dragState.orig.x,
      y: dragState.orig.y,
      width: snapToGrid(dragState.orig.width + dx, grid, snap),
      height: snapToGrid(dragState.orig.height + dy, grid, snap),
    })!;
  }
  try {
    spec = applyElementPatch(spec, dragState.id, { position: next });
  } catch {
    return;
  }
  dirty = true;
  approved = false;
  renderBlockout();
  renderChrome();
}

function onBlockPointerUp() {
  if (!dragState) return;
  dragState = null;
  schedulePersist();
  renderDockForms();
}

function readCfgNumber(id: string, fallback: number): number {
  const el = $(id) as HTMLInputElement | null;
  const n = Number(el?.value);
  return Number.isFinite(n) ? n : fallback;
}

function applyLayoutForm() {
  pushUndo();
  spec = validateDesignSpec({
    ...spec,
    canvas: {
      ...spec.canvas,
      width: readCfgNumber("canvas-cfg-width", spec.canvas.width),
      height: readCfgNumber("canvas-cfg-height", spec.canvas.height),
      density: (($("canvas-cfg-density") as HTMLSelectElement | null)?.value ||
        spec.canvas.density) as DesignSpec["canvas"]["density"],
      grid_enabled: !!($("canvas-cfg-grid") as HTMLInputElement | null)?.checked,
      snap_to_grid: !!($("canvas-cfg-snap") as HTMLInputElement | null)?.checked,
      margins: readCfgNumber("canvas-cfg-margins", spec.canvas.margins),
      spacing: readCfgNumber("canvas-cfg-spacing", spec.canvas.spacing),
      layout_template: ($("canvas-cfg-template") as HTMLInputElement | null)?.value || "",
      navigation_placement: ($("canvas-cfg-nav") as HTMLSelectElement | null)?.value || "top",
    },
  });
  markDirty();
  renderAll();
}

function applyStyleForm() {
  pushUndo();
  const palette = (($("canvas-cfg-palette") as HTMLInputElement | null)?.value || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  spec = validateDesignSpec({
    ...spec,
    style: {
      ...spec.style,
      theme: (($("canvas-cfg-theme") as HTMLSelectElement | null)?.value ||
        spec.style.theme) as DesignSpec["style"]["theme"],
      palette: palette.length ? palette : spec.style.palette,
      font: ($("canvas-cfg-font") as HTMLInputElement | null)?.value || spec.style.font,
      corner_radius: readCfgNumber("canvas-cfg-radius", spec.style.corner_radius),
      borders: !!($("canvas-cfg-borders") as HTMLInputElement | null)?.checked,
      shadows: !!($("canvas-cfg-shadows") as HTMLInputElement | null)?.checked,
    },
    generation: {
      creative_freedom: (($("canvas-cfg-freedom") as HTMLSelectElement | null)?.value ||
        spec.generation.creative_freedom) as DesignSpec["generation"]["creative_freedom"],
      data_policy: (($("canvas-cfg-data-policy") as HTMLSelectElement | null)?.value ||
        spec.generation.data_policy) as DesignSpec["generation"]["data_policy"],
    },
  });
  markDirty();
  renderAll();
}

function applyContextForm() {
  pushUndo();
  const title = ($("canvas-cfg-title") as HTMLInputElement | null)?.value || spec.dashboard.title;
  spec = validateDesignSpec({
    ...spec,
    dashboard: {
      ...spec.dashboard,
      title,
      audience: ($("canvas-cfg-audience") as HTMLInputElement | null)?.value || "",
      objective: ($("canvas-cfg-objective") as HTMLTextAreaElement | null)?.value || "",
      business_subject: ($("canvas-cfg-subject") as HTMLInputElement | null)?.value || "",
      additional_instructions: ($("canvas-cfg-extra") as HTMLTextAreaElement | null)?.value || "",
    },
  });
  markDirty();
  renderAll();
}

function togglePromptInspect() {
  const panel = $("canvas-prompt-inspect");
  if (!panel) return;
  panel.hidden = !panel.hidden;
  if (!panel.hidden) renderPromptInspect();
}

export function wireCanvasStage() {
  if (wired) return;
  const root = $("stage-canvas");
  if (!root) return;
  wired = true;

  document.querySelectorAll<HTMLButtonElement>("[data-canvas-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.getAttribute("data-canvas-tab") as WorkspaceTab | null;
      if (tab) setWorkspaceTab(tab);
    });
  });
  document.querySelectorAll<HTMLButtonElement>("[data-canvas-dock-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.getAttribute("data-canvas-dock-tab") as DesignDockTab | null;
      if (tab) setDesignDockTab(tab);
    });
  });

  $("canvas-undo")?.addEventListener("click", () => undo());
  $("canvas-redo")?.addEventListener("click", () => redo());
  $("canvas-generate")?.addEventListener("click", () => void requestGenerate());
  $("canvas-approve")?.addEventListener("click", () => approveDesign());
  $("canvas-add-element")?.addEventListener("click", () => addElement("kpi_card"));
  $("canvas-export-spec")?.addEventListener("click", () => exportSpecJson());
  $("canvas-export-png")?.addEventListener("click", () => exportMockupPng());
  $("canvas-export-wireframe")?.addEventListener("click", () => exportWireframePng());
  $("canvas-export-blueprint")?.addEventListener("click", () => exportBlueprint());
  $("canvas-inspect-prompt")?.addEventListener("click", () => togglePromptInspect());
  $("canvas-zoom-fit")?.addEventListener("click", () => {
    zoom = 1;
    renderBlockout();
  });
  $("canvas-crop-attach")?.addEventListener("click", () => attachCropToChat());
  $("canvas-crop-toggle")?.addEventListener("click", () => {
    cropMode = !cropMode;
    $("canvas-crop-toggle")?.classList.toggle("is-active", cropMode);
    setStatusBanner(cropMode ? "Crop mode: drag on the mockup to select a region." : "");
  });

  $("canvas-design-title")?.addEventListener("change", () => {
    const title = ($("canvas-design-title") as HTMLInputElement).value.trim() || "Untitled dashboard";
    pushUndo();
    spec = validateDesignSpec({ ...spec, dashboard: { ...spec.dashboard, title } });
    markDirty();
    renderAll();
  });

  [
    "canvas-cfg-width",
    "canvas-cfg-height",
    "canvas-cfg-density",
    "canvas-cfg-grid",
    "canvas-cfg-snap",
    "canvas-cfg-margins",
    "canvas-cfg-spacing",
    "canvas-cfg-template",
    "canvas-cfg-nav",
  ].forEach((id) => $(id)?.addEventListener("change", () => applyLayoutForm()));
  [
    "canvas-cfg-theme",
    "canvas-cfg-palette",
    "canvas-cfg-font",
    "canvas-cfg-radius",
    "canvas-cfg-borders",
    "canvas-cfg-shadows",
    "canvas-cfg-freedom",
    "canvas-cfg-data-policy",
  ].forEach((id) => $(id)?.addEventListener("change", () => applyStyleForm()));
  [
    "canvas-cfg-title",
    "canvas-cfg-audience",
    "canvas-cfg-objective",
    "canvas-cfg-subject",
    "canvas-cfg-extra",
  ].forEach((id) => $(id)?.addEventListener("change", () => applyContextForm()));

  $("canvas-elements-list")?.addEventListener("click", (e) => {
    const t = (e.target as HTMLElement | null)?.closest("[data-select-element]") as HTMLElement | null;
    const id = t?.getAttribute("data-select-element");
    if (id) selectElement(id);
  });

  const surface = $("canvas-blockout-surface");
  surface?.addEventListener("pointerdown", (e) => onBlockPointerDown(e as PointerEvent));
  surface?.addEventListener("pointermove", (e) => onBlockPointerMove(e as PointerEvent));
  surface?.addEventListener("pointerup", () => onBlockPointerUp());
  surface?.addEventListener("pointercancel", () => onBlockPointerUp());

  // Local crop on mockup (no AI).
  const mockup = $("canvas-mockup-frame");
  let cropDrag: null | { x0: number; y0: number } = null;
  mockup?.addEventListener("pointerdown", (e) => {
    if (!cropMode || workspaceTab !== "mockup") return;
    const frame = mockup;
    const rect = frame.getBoundingClientRect();
    const x = clamp((e.clientX - rect.left) / rect.width);
    const y = clamp((e.clientY - rect.top) / rect.height);
    cropDrag = { x0: x, y0: y };
    cropRect = { x, y, width: 0.02, height: 0.02 };
    frame.setPointerCapture((e as PointerEvent).pointerId);
  });
  mockup?.addEventListener("pointermove", (e) => {
    if (!cropDrag || !mockup) return;
    const rect = mockup.getBoundingClientRect();
    const x1 = clamp((e.clientX - rect.left) / rect.width);
    const y1 = clamp((e.clientY - rect.top) / rect.height);
    cropRect = normalizePosition({
      x: Math.min(cropDrag.x0, x1),
      y: Math.min(cropDrag.y0, y1),
      width: Math.abs(x1 - cropDrag.x0),
      height: Math.abs(y1 - cropDrag.y0),
    });
    const overlay = $("canvas-crop-overlay");
    if (overlay && cropRect) {
      overlay.hidden = false;
      overlay.style.left = `${cropRect.x * 100}%`;
      overlay.style.top = `${cropRect.y * 100}%`;
      overlay.style.width = `${cropRect.width * 100}%`;
      overlay.style.height = `${cropRect.height * 100}%`;
    }
  });
  mockup?.addEventListener("pointerup", () => {
    cropDrag = null;
  });

  document.addEventListener("rune:connected-file", ((e: CustomEvent) => {
    const id = e.detail?.projectId;
    if (id) void loadCanvasForFile(String(id));
  }) as EventListener);

  document.addEventListener("rune:stage", ((e: CustomEvent) => {
    if (e.detail?.stage === "canvas") {
      void refreshCapability();
      renderAll();
    }
  }) as EventListener);

  setWorkspaceTab("blockout");
  setDesignDockTab("layout");
  void loadCanvasForFile(activeFileKey);
}

export function getCanvasSpecForTests(): DesignSpec {
  return cloneSpec(spec);
}

export {
  compilePrompt,
  buildBlueprintMarkdown,
  validateDesignSpec,
  defaultDesignSpec,
  specFingerprint,
  isPreviewStale,
  applyElementPatch,
  normalizePosition,
};
