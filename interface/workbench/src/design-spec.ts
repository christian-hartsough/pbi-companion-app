/** Canvas design specification: types, validation, fingerprints, defaults (Phase 1). */

export const CANVAS_SCHEMA_VERSION = 1;
export const MAX_CANVAS_VERSIONS = 50;

export type ElementType =
  | "kpi_card"
  | "line_chart"
  | "column_chart"
  | "bar_chart"
  | "area_chart"
  | "combo_chart"
  | "donut_chart"
  | "table"
  | "matrix"
  | "slicer"
  | "text_insight"
  | "image_logo"
  | "navigation"
  | "container";

export type Density = "compact" | "balanced" | "spacious";
export type ThemeId = "dark" | "light" | "custom";
export type CreativeFreedom = "strict" | "balanced" | "experimental";
export type DataPolicy = "synthetic_only" | "model_aware_synthetic";

export type PositionBox = { x: number; y: number; width: number; height: number };

export type DesignElement = {
  id: string;
  type: ElementType;
  title: string;
  purpose: string;
  measure_refs: string[];
  dimension_refs: string[];
  position: PositionBox | null;
  locked: boolean;
  priority: number;
  comparison_period?: string;
};

export type DesignSpec = {
  schema_version: number;
  design_id: string;
  model_id: string | null;
  dashboard: {
    title: string;
    audience: string;
    objective: string;
    additional_instructions: string;
    business_subject: string;
  };
  canvas: {
    width: number;
    height: number;
    density: Density;
    grid_enabled: boolean;
    snap_to_grid: boolean;
    grid_size: number;
    orientation: string;
    margins: number;
    spacing: number;
    layout_template: string;
    navigation_placement: string;
  };
  style: {
    theme: ThemeId;
    palette: string[];
    font: string;
    corner_radius: number;
    background: string;
    borders: boolean;
    shadows: boolean;
    chart_label_density: string;
    branding: string;
  };
  elements: DesignElement[];
  reference_ids: string[];
  generation: {
    creative_freedom: CreativeFreedom;
    data_policy: DataPolicy;
  };
};

export type DesignVersionStatus = "pending" | "ready" | "failed" | "cancelled";

export type DesignVersion = {
  id: string;
  parent_id?: string | null;
  created_at: string;
  status: DesignVersionStatus;
  fingerprint: string;
  prompt: string;
  revision_instructions?: string;
  image_asset_id?: string | null;
  image_data_url?: string | null;
  provider?: string | null;
  model?: string | null;
  error?: string | null;
  cost_unknown?: boolean;
};

export type ImageGenCapability = {
  available: boolean;
  supports_edit?: boolean;
  supports_cancel?: boolean;
  reason: string;
  provider?: string | null;
  model?: string | null;
};

const ELEMENT_TYPES = new Set<ElementType>([
  "kpi_card",
  "line_chart",
  "column_chart",
  "bar_chart",
  "area_chart",
  "combo_chart",
  "donut_chart",
  "table",
  "matrix",
  "slicer",
  "text_insight",
  "image_logo",
  "navigation",
  "container",
]);

const HEX = /^#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})$/;

function clamp01(n: number): number {
  return Math.max(0, Math.min(1, n));
}

export function normalizePosition(pos: PositionBox | null | undefined): PositionBox | null {
  if (pos == null) return null;
  let x = clamp01(Number(pos.x));
  let y = clamp01(Number(pos.y));
  const width = Math.max(0.02, clamp01(Number(pos.width)));
  const height = Math.max(0.02, clamp01(Number(pos.height)));
  if (x + width > 1) x = Math.max(0, 1 - width);
  if (y + height > 1) y = Math.max(0, 1 - height);
  return {
    x: +x.toFixed(6),
    y: +y.toFixed(6),
    width: +width.toFixed(6),
    height: +height.toFixed(6),
  };
}

export function defaultDesignSpec(opts?: { designId?: string; title?: string }): DesignSpec {
  return {
    schema_version: CANVAS_SCHEMA_VERSION,
    design_id: opts?.designId || "design-001",
    model_id: null,
    dashboard: {
      title: opts?.title || "Sales Performance",
      audience: "executive",
      objective: "Monitor revenue and profitability",
      additional_instructions: "",
      business_subject: "Contoso sales",
    },
    canvas: {
      width: 1920,
      height: 1080,
      density: "balanced",
      grid_enabled: true,
      snap_to_grid: true,
      grid_size: 0.05,
      orientation: "landscape",
      margins: 0.04,
      spacing: 0.02,
      layout_template: "executive",
      navigation_placement: "top",
    },
    style: {
      theme: "dark",
      palette: ["#33E6FF", "#1AA6B8", "#8B9AAB"],
      font: "Segoe UI",
      corner_radius: 6,
      background: "panel",
      borders: true,
      shadows: false,
      chart_label_density: "balanced",
      branding: "",
    },
    elements: [
      {
        id: "kpi_revenue",
        type: "kpi_card",
        title: "Revenue",
        purpose: "Headline revenue KPI",
        measure_refs: ["Sales Amount"],
        dimension_refs: [],
        position: { x: 0.04, y: 0.08, width: 0.28, height: 0.16 },
        locked: false,
        priority: 1,
      },
      {
        id: "sales_trend",
        type: "line_chart",
        title: "Monthly Sales Trend",
        purpose: "Show revenue movement over time",
        measure_refs: ["Sales Amount"],
        dimension_refs: ["Month"],
        position: { x: 0.04, y: 0.28, width: 0.6, height: 0.4 },
        locked: true,
        priority: 2,
      },
      {
        id: "product_mix",
        type: "donut_chart",
        title: "Product Mix",
        purpose: "Share by product category",
        measure_refs: ["Sales Amount"],
        dimension_refs: ["Product Category"],
        position: { x: 0.68, y: 0.28, width: 0.28, height: 0.4 },
        locked: false,
        priority: 3,
      },
    ],
    reference_ids: [],
    generation: {
      creative_freedom: "balanced",
      data_policy: "synthetic_only",
    },
  };
}

export function validateDesignSpec(raw: unknown): DesignSpec {
  if (!raw || typeof raw !== "object") throw new Error("design spec must be an object");
  const r = raw as Record<string, any>;
  if (Number(r.schema_version) !== CANVAS_SCHEMA_VERSION) {
    throw new Error(`unsupported schema_version ${r.schema_version}`);
  }
  const designId = String(r.design_id || "").trim();
  if (!designId) throw new Error("design_id is required");

  const dashboardIn = r.dashboard && typeof r.dashboard === "object" ? r.dashboard : {};
  const canvasIn = r.canvas && typeof r.canvas === "object" ? r.canvas : {};
  const styleIn = r.style && typeof r.style === "object" ? r.style : {};
  const generationIn = r.generation && typeof r.generation === "object" ? r.generation : {};
  const elementsIn = Array.isArray(r.elements) ? r.elements : [];

  const width = Number(canvasIn.width || 1920);
  const height = Number(canvasIn.height || 1080);
  if (width < 320 || height < 240) throw new Error("canvas dimensions must be at least 320×240");

  const density = String(canvasIn.density || "balanced") as Density;
  if (!["compact", "balanced", "spacious"].includes(density)) throw new Error(`unsupported density ${density}`);

  const theme = String(styleIn.theme || "dark") as ThemeId;
  if (!["dark", "light", "custom"].includes(theme)) throw new Error(`unsupported theme ${theme}`);

  const palette: string[] = [];
  for (const color of Array.isArray(styleIn.palette) ? styleIn.palette : []) {
    const c = String(color).trim();
    if (!HEX.test(c)) throw new Error(`invalid HEX color ${c}`);
    palette.push(c.length === 7 ? c.toUpperCase() : c);
  }

  const creative = String(generationIn.creative_freedom || "balanced") as CreativeFreedom;
  if (!["strict", "balanced", "experimental"].includes(creative)) {
    throw new Error(`unsupported creative_freedom ${creative}`);
  }
  const dataPolicy = String(generationIn.data_policy || "synthetic_only") as DataPolicy;
  if (!["synthetic_only", "model_aware_synthetic"].includes(dataPolicy)) {
    throw new Error(`unsupported data_policy ${dataPolicy}`);
  }

  const seen = new Set<string>();
  const elements: DesignElement[] = [];
  for (const item of elementsIn) {
    if (!item || typeof item !== "object") throw new Error("each element must be an object");
    const eid = String(item.id || "").trim();
    if (!eid) throw new Error("element id is required");
    if (seen.has(eid)) throw new Error(`duplicate element id ${eid}`);
    seen.add(eid);
    const etype = String(item.type || "").trim() as ElementType;
    if (!ELEMENT_TYPES.has(etype)) throw new Error(`unsupported element type ${etype}`);
    elements.push({
      id: eid,
      type: etype,
      title: String(item.title || eid),
      purpose: String(item.purpose || ""),
      measure_refs: (Array.isArray(item.measure_refs) ? item.measure_refs : [])
        .map((m: unknown) => String(m).trim())
        .filter(Boolean),
      dimension_refs: (Array.isArray(item.dimension_refs) ? item.dimension_refs : [])
        .map((d: unknown) => String(d).trim())
        .filter(Boolean),
      position: normalizePosition(item.position),
      locked: !!item.locked,
      priority: Number(item.priority || 0),
      comparison_period: String(item.comparison_period || ""),
    });
  }

  return {
    schema_version: CANVAS_SCHEMA_VERSION,
    design_id: designId,
    model_id: r.model_id ?? null,
    dashboard: {
      title: String(dashboardIn.title || "Untitled dashboard"),
      audience: String(dashboardIn.audience || ""),
      objective: String(dashboardIn.objective || ""),
      additional_instructions: String(dashboardIn.additional_instructions || ""),
      business_subject: String(dashboardIn.business_subject || ""),
    },
    canvas: {
      width,
      height,
      density,
      grid_enabled: canvasIn.grid_enabled !== false,
      snap_to_grid: canvasIn.snap_to_grid !== false,
      grid_size: Number(canvasIn.grid_size || 0.05),
      orientation: String(canvasIn.orientation || "landscape"),
      margins: Number(canvasIn.margins || 0.04),
      spacing: Number(canvasIn.spacing || 0.02),
      layout_template: String(canvasIn.layout_template || ""),
      navigation_placement: String(canvasIn.navigation_placement || "top"),
    },
    style: {
      theme,
      palette: palette.length ? palette : ["#33E6FF", "#1AA6B8", "#8B9AAB"],
      font: String(styleIn.font || "Segoe UI"),
      corner_radius: Number(styleIn.corner_radius || 6),
      background: String(styleIn.background || "panel"),
      borders: styleIn.borders !== false,
      shadows: !!styleIn.shadows,
      chart_label_density: String(styleIn.chart_label_density || "balanced"),
      branding: String(styleIn.branding || ""),
    },
    elements,
    reference_ids: (Array.isArray(r.reference_ids) ? r.reference_ids : [])
      .map((x: unknown) => String(x).trim())
      .filter(Boolean),
    generation: {
      creative_freedom: creative,
      data_policy: dataPolicy,
    },
  };
}

/** FNV-1a 64-bit, matching the Python store for stale detection. */
export function specFingerprint(spec: DesignSpec): string {
  const normalized = validateDesignSpec(spec);
  const blob = JSON.stringify(normalized, Object.keys(normalized).sort());
  // Stable key order via recursive sort:
  const stable = JSON.stringify(sortKeys(normalized));
  let h = 14695981039346656037n;
  const bytes = new TextEncoder().encode(stable);
  for (const b of bytes) {
    h ^= BigInt(b);
    h = (h * 1099511628211n) & 0xffffffffffffffffn;
  }
  void blob;
  return h.toString(16).padStart(16, "0");
}

function sortKeys(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(sortKeys);
  if (value && typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const key of Object.keys(value as object).sort()) {
      out[key] = sortKeys((value as Record<string, unknown>)[key]);
    }
    return out;
  }
  return value;
}

export function isPreviewStale(specFp: string, versionFp: string | null | undefined): boolean {
  if (!versionFp) return false;
  return specFp !== versionFp;
}

export function applyElementPatch(
  spec: DesignSpec,
  elementId: string,
  patch: {
    position?: PositionBox | null;
    title?: string;
    locked?: boolean;
    type?: ElementType;
    delete?: boolean;
  },
  opts?: { respectLocks?: boolean },
): DesignSpec {
  const validated = validateDesignSpec(spec);
  const respectLocks = opts?.respectLocks !== false;
  const idx = validated.elements.findIndex((e) => e.id === elementId);
  if (idx < 0) throw new Error(`unknown element ${elementId}`);
  const current = { ...validated.elements[idx] };
  if (respectLocks && current.locked) {
    if ("position" in patch || patch.delete === true) {
      throw new Error(`element ${elementId} is locked`);
    }
  }
  if (patch.delete === true) {
    validated.elements = validated.elements.filter((e) => e.id !== elementId);
    return validated;
  }
  if ("position" in patch) current.position = normalizePosition(patch.position ?? null);
  if (patch.title != null) current.title = String(patch.title);
  if (patch.locked != null) current.locked = !!patch.locked;
  if (patch.type != null) {
    if (!ELEMENT_TYPES.has(patch.type)) throw new Error(`unsupported element type ${patch.type}`);
    current.type = patch.type;
  }
  validated.elements = validated.elements.map((e, i) => (i === idx ? current : e));
  return validated;
}

export function snapToGrid(value: number, gridSize: number, enabled: boolean): number {
  if (!enabled || gridSize <= 0) return clamp01(value);
  return clamp01(Math.round(value / gridSize) * gridSize);
}

export function newElementId(type: ElementType, existing: DesignElement[]): string {
  const base = type.replace(/_chart$/, "").replace(/_/g, "");
  let n = 1;
  const ids = new Set(existing.map((e) => e.id));
  while (ids.has(`${base}_${n}`)) n += 1;
  return `${base}_${n}`;
}

export const ELEMENT_TYPE_LABELS: Record<ElementType, string> = {
  kpi_card: "KPI / card",
  line_chart: "Line",
  column_chart: "Column",
  bar_chart: "Bar",
  area_chart: "Area",
  combo_chart: "Combo",
  donut_chart: "Donut",
  table: "Table",
  matrix: "Matrix",
  slicer: "Slicer / filter",
  text_insight: "Text / insight",
  image_logo: "Image / logo",
  navigation: "Navigation",
  container: "Container",
};
