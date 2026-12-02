/** History Change Log: Contoso seed + live per-file ledger.
 *
 * Durable path (shell): `{data_root}/history/{file_key}/ledger.json`
 * Cap: MAX_HISTORY_PER_FILE (200). Contoso seed is UI-only when the store is empty.
 * Browser without pywebview mirrors to localStorage for offline demos only.
 */

export type ChangeKind =
  | "measure"
  | "column"
  | "table"
  | "relationship"
  | "documentation"
  | "standards"
  | "property"
  | "restore"
  | "multi"
  | "delete";

export type ChangeSource = "manual" | "ai" | "local" | "external" | "restore";
export type ChangeStatus = "created" | "modified" | "deleted";
export type SourceFilter = "all" | "manual" | "ai" | "local";

export type HistoryChange = {
  id: string;
  objectKey: string;
  title: string;
  description: string;
  kind: ChangeKind;
  source: ChangeSource;
  sourceLabel: string;
  status: ChangeStatus;
  version: number;
  at: string; // ISO
  author: string;
  changes: {
    diff: string;
    properties: { name: string; before: string; after: string }[];
  };
  impact: { dependsOn: string[]; affected: string[] };
  validation: {
    previousResult?: string;
    currentResult?: string;
    tests: string;
    standards: string;
  };
  detailsExtra: Record<string, string>;
};

export type ObjectVersion = {
  version: number;
  title: string;
  at: string;
  sourceLabel: string;
  kindLabel: string;
  current?: boolean;
  checkpoint?: boolean;
  changeId?: string;
};

const DAY = "2026-12-02";

/** Contoso Sales demo ledger (illustrative). Newest first within the day. */
export const DEMO_HISTORY_CHANGES: HistoryChange[] = [
  {
    id: "chg-sales-v3",
    objectKey: "measure:sales-amount",
    title: "Sales Amount",
    description: "Updated calculation logic",
    kind: "measure",
    source: "ai",
    sourceLabel: "AI-assisted",
    status: "modified",
    version: 3,
    at: `${DAY}T10:24:00-05:00`,
    author: "Rune",
    changes: {
      diff: `  Sales Amount =\n- SUM ( 'Fact Sales'[Amount] )\n+ CALCULATE (\n+     SUM ( 'Fact Sales'[Amount] ),\n+     'Fact Sales'[Order Status] <> "Cancelled"\n+ )`,
      properties: [
        { name: "Expression", before: "SUM (...)", after: "CALCULATE ( SUM (...), … )" },
        { name: "Format", before: "Currency ($)", after: "Currency ($)" },
      ],
    },
    impact: {
      dependsOn: ["Fact Sales[Amount]", "Fact Sales[Order Status]"],
      affected: ["Gross Margin", "Margin %", "Sales YTD"],
    },
    validation: {
      previousResult: "$1,248,310",
      currentResult: "Full data access required",
      tests: "2 stub tests · not run offline",
      standards: "Measure naming · pass",
    },
    detailsExtra: { table: "Fact Sales", changeId: "chg-sales-v3", project: "Contoso Sales" },
  },
  {
    id: "chg-margin-v1",
    objectKey: "measure:margin-pct",
    title: "Margin %",
    description: "Created calculation",
    kind: "measure",
    source: "manual",
    sourceLabel: "Manual",
    status: "created",
    version: 1,
    at: `${DAY}T10:18:00-05:00`,
    author: "You",
    changes: {
      diff: `+ Margin % =\n+ DIVIDE ( [Gross Margin], [Sales Amount] )`,
      properties: [
        { name: "Data type", before: "—", after: "Decimal number" },
        { name: "Format", before: "—", after: "Percentage" },
      ],
    },
    impact: { dependsOn: ["Gross Margin", "Sales Amount"], affected: [] },
    validation: {
      previousResult: "—",
      currentResult: "Full data access required",
      tests: "No tests bound",
      standards: "New measure · review pending",
    },
    detailsExtra: { table: "Fact Sales", changeId: "chg-margin-v1", project: "Contoso Sales" },
  },
  {
    id: "chg-cost-std",
    objectKey: "measure:cost-amount",
    title: "Cost Amount",
    description: "Enforced formatting standards",
    kind: "standards",
    source: "local",
    sourceLabel: "Local tool",
    status: "modified",
    version: 2,
    at: `${DAY}T09:45:00-05:00`,
    author: "Rune",
    changes: {
      diff: `  Cost Amount =\n  SUM ( 'Fact Sales'[Cost] )\n  // format → Currency ($)`,
      properties: [{ name: "Format", before: "General", after: "Currency ($)" }],
    },
    impact: { dependsOn: ["Fact Sales[Cost]"], affected: ["Gross Margin"] },
    validation: {
      previousResult: "$812,440",
      currentResult: "Full data access required",
      tests: "Format assertion · stub pass",
      standards: "Currency format · enforced",
    },
    detailsExtra: { table: "Fact Sales", changeId: "chg-cost-std", tool: "Standards rail" },
  },
  {
    id: "chg-rel-prod",
    objectKey: "relationship:dim-product-fact-sales",
    title: "Dim Product → Fact Sales",
    description: "Updated relationship",
    kind: "relationship",
    source: "manual",
    sourceLabel: "Manual",
    status: "modified",
    version: 2,
    at: `${DAY}T09:32:00-05:00`,
    author: "You",
    changes: {
      diff: `  Dim Product[ProductKey] → Fact Sales[ProductKey]\n- Cross-filter: Single\n+ Cross-filter: Both`,
      properties: [
        { name: "Cardinality", before: "1:*", after: "1:*" },
        { name: "Cross-filter", before: "Single", after: "Both" },
      ],
    },
    impact: {
      dependsOn: ["Dim Product[ProductKey]", "Fact Sales[ProductKey]"],
      affected: ["Product hierarchy visuals (Canvas stub)"],
    },
    validation: {
      tests: "Relationship active · stub",
      standards: "Naming · pass",
    },
    detailsExtra: { changeId: "chg-rel-prod", project: "Contoso Sales" },
  },
  {
    id: "chg-legacy-del",
    objectKey: "measure:legacy-sales-ytd",
    title: "Legacy Sales YTD",
    description: "Removed obsolete calculation",
    kind: "delete",
    source: "manual",
    sourceLabel: "Manual",
    status: "deleted",
    version: 5,
    at: `${DAY}T09:15:00-05:00`,
    author: "You",
    changes: {
      diff: `- Legacy Sales YTD =\n- TOTALYTD ( [Sales Amount], 'Dim Date'[Date] )`,
      properties: [{ name: "Presence", before: "Exists", after: "Deleted" }],
    },
    impact: { dependsOn: [], affected: ["Board stub KPI (Canvas)"] },
    validation: {
      previousResult: "$4.2M",
      tests: "Not applicable",
      standards: "Obsolete measure · removed",
    },
    detailsExtra: { changeId: "chg-legacy-del", project: "Contoso Sales" },
  },
];

export const DEMO_OBJECT_VERSIONS: Record<string, ObjectVersion[]> = {
  "measure:sales-amount": [
    {
      version: 5,
      title: "Excluded cancelled orders",
      at: "2026-12-02T10:24:00-05:00",
      sourceLabel: "AI-assisted",
      kindLabel: "Logic change",
      current: true,
      changeId: "chg-sales-v3",
    },
    {
      version: 4,
      title: "Added business documentation",
      at: "2026-12-01T16:10:00-05:00",
      sourceLabel: "AI-assisted",
      kindLabel: "Documentation",
    },
    {
      version: 3,
      title: "Production baseline",
      at: "2026-11-28T11:00:00-05:00",
      sourceLabel: "Named checkpoint",
      kindLabel: "Checkpoint",
      checkpoint: true,
    },
    {
      version: 2,
      title: "Enforced DAX standards",
      at: "2026-11-27T14:22:00-05:00",
      sourceLabel: "Local operation",
      kindLabel: "Formatting",
    },
    {
      version: 1,
      title: "Initial creation",
      at: "2026-11-26T09:05:00-05:00",
      sourceLabel: "Manual",
      kindLabel: "Create",
    },
  ],
};

export function sourceFilterMatches(filter: SourceFilter, source: ChangeSource): boolean {
  if (filter === "all") return true;
  if (filter === "manual") return source === "manual";
  if (filter === "ai") return source === "ai";
  if (filter === "local") return source === "local" || source === "restore";
  return true;
}

export function formatHistoryTime(iso: string): string {
  try {
    return new Intl.DateTimeFormat("en-US", {
      hour: "numeric",
      minute: "2-digit",
      timeZone: "America/New_York",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export function formatHistoryDay(iso: string): string {
  try {
    return new Intl.DateTimeFormat("en-US", {
      weekday: "long",
      month: "long",
      day: "numeric",
      timeZone: "America/New_York",
    }).format(new Date(iso));
  } catch {
    return "Today";
  }
}

export function formatHistoryShortDate(iso: string): string {
  try {
    return new Intl.DateTimeFormat("en-US", {
      month: "short",
      day: "numeric",
      timeZone: "America/New_York",
    }).format(new Date(iso));
  } catch {
    return iso.slice(0, 10);
  }
}

export function statusLabel(status: ChangeStatus): string {
  if (status === "created") return "Created";
  if (status === "deleted") return "Deleted";
  return "Modified";
}

export function kindGlyph(kind: ChangeKind): string {
  switch (kind) {
    case "measure":
      return "Σ";
    case "column":
      return "▥";
    case "table":
      return "▦";
    case "relationship":
      return "☍";
    case "documentation":
      return "¶";
    case "standards":
      return "☑";
    case "property":
      return "☰";
    case "restore":
      return "↺";
    case "multi":
      return "⧉";
    case "delete":
      return "⌫";
    default:
      return "•";
  }
}

export const SOURCE_LABELS: Record<ChangeSource, string> = {
  manual: "Manual",
  ai: "AI-assisted",
  local: "Local tool",
  external: "Externally detected",
  restore: "Restoration",
};

export const KIND_LABELS: Record<ChangeKind, string> = {
  measure: "Measure",
  column: "Column",
  table: "Table",
  relationship: "Relationship",
  documentation: "Documentation",
  standards: "Standards enforcement",
  property: "Object property",
  restore: "Previous version restored",
  multi: "Multi-change commit",
  delete: "Delete",
};

/** Matches core `MAX_HISTORY_PER_FILE`. */
export const MAX_HISTORY_PER_FILE = 200;

export type HistoryRecordInput = {
  objectKey: string;
  title: string;
  description: string;
  kind: ChangeKind;
  source: ChangeSource;
  status?: ChangeStatus;
  version?: number;
  author?: string;
  diff?: string;
  properties?: { name: string; before: string; after: string }[];
  impact?: { dependsOn: string[]; affected: string[] };
  validation?: {
    previousResult?: string;
    currentResult?: string;
    tests: string;
    standards: string;
  };
  detailsExtra?: Record<string, string>;
  at?: string;
};

type HistoryPersistBridge = {
  load: (fileKey: string) => Promise<HistoryChange[] | null>;
  save: (fileKey: string, changes: HistoryChange[]) => Promise<boolean>;
};

let activeFileKey = "default";
/** True when disk/local store had no ledger — Contoso seed is shown until a live write. */
let showingSeed = true;
/** True while a durable load is in flight — UI shows empty, never Contoso flash. */
let loadingHistory = false;
let liveChanges: HistoryChange[] = [];
let persistBridge: HistoryPersistBridge | null = null;
/** Bumped on every `loadHistoryForFile` so a slower prior load cannot apply. */
let loadGeneration = 0;
/** Debounced write captures key+snapshot so a later file switch cannot mis-key it. */
let pendingPersist: { key: string; changes: HistoryChange[] } | null = null;
let persistTimer: ReturnType<typeof setTimeout> | null = null;
let ledgerListeners: Array<() => void> = [];

const LOCAL_STORAGE_PREFIX = "rune.history.v1.";

export function getActiveHistoryFileKey(): string {
  return activeFileKey;
}

export function isShowingHistorySeed(): boolean {
  return showingSeed && !loadingHistory;
}

export function isHistoryLedgerLoading(): boolean {
  return loadingHistory;
}

export function getLedgerChanges(): HistoryChange[] {
  if (loadingHistory) return [];
  return showingSeed ? DEMO_HISTORY_CHANGES : liveChanges;
}

export function onHistoryLedgerChange(listener: () => void): () => void {
  ledgerListeners.push(listener);
  return () => {
    ledgerListeners = ledgerListeners.filter((l) => l !== listener);
  };
}

function notifyLedgerListeners() {
  for (const listener of ledgerListeners.slice()) {
    try {
      listener();
    } catch {
      /* ignore listener errors */
    }
  }
}

export function setHistoryPersistBridge(bridge: HistoryPersistBridge | null) {
  persistBridge = bridge;
}

/** Test helper — resets module ledger state between race cases. */
export function resetHistoryLedgerForTests() {
  activeFileKey = "default";
  showingSeed = true;
  loadingHistory = false;
  liveChanges = [];
  loadGeneration = 0;
  cancelPendingPersist();
  persistBridge = null;
  ledgerListeners = [];
}

function nextChangeId(): string {
  return "chg-live-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 7);
}

function nextVersionFor(objectKey: string): number {
  const related = getLedgerChanges().filter((c) => c.objectKey === objectKey);
  let max = 0;
  for (const c of related) if (c.version > max) max = c.version;
  return max + 1;
}

function lineDiffLocal(before: string, after: string): string {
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

export function buildExpressionDiff(before: string, after: string): string {
  return lineDiffLocal(before, after);
}

function cancelPendingPersist() {
  if (persistTimer != null) {
    clearTimeout(persistTimer);
    persistTimer = null;
  }
  pendingPersist = null;
}

async function writeLedger(key: string, changes: HistoryChange[]): Promise<boolean> {
  const capped = changes.slice(0, MAX_HISTORY_PER_FILE);
  if (persistBridge) {
    try {
      const ok = await persistBridge.save(key, capped);
      if (ok) return true;
      // Bridge present but unavailable (no pywebview) — mirror locally for demos.
    } catch {
      /* fall through to local mirror */
    }
  }
  try {
    window.localStorage?.setItem(LOCAL_STORAGE_PREFIX + key, JSON.stringify({ changes: capped }));
    return true;
  } catch {
    return false;
  }
}

function schedulePersist() {
  // Never queue a write while a durable load owns the file — a 120ms debounce
  // firing before cancelPendingPersist would clobber disk with a partial snapshot.
  if (showingSeed || loadingHistory) return;
  // Capture key + snapshot now — a later file switch must not redirect this write.
  pendingPersist = {
    key: activeFileKey,
    changes: liveChanges.slice(0, MAX_HISTORY_PER_FILE),
  };
  if (persistTimer != null) clearTimeout(persistTimer);
  persistTimer = setTimeout(() => {
    persistTimer = null;
    void flushPendingPersist();
  }, 120);
}

/** Flush a debounced persist (no-op if none). Used on file switch and explicit save. */
export async function flushPendingPersist(): Promise<boolean> {
  if (persistTimer != null) {
    clearTimeout(persistTimer);
    persistTimer = null;
  }
  const pending = pendingPersist;
  pendingPersist = null;
  if (!pending) return false;
  // Drop mid-load snapshots rather than writing them under the new key.
  if (loadingHistory) return false;
  return writeLedger(pending.key, pending.changes);
}

export async function persistHistoryLedger(): Promise<boolean> {
  if (loadingHistory) return false;
  if (pendingPersist) {
    return flushPendingPersist();
  }
  if (showingSeed) return false;
  const capped = liveChanges.slice(0, MAX_HISTORY_PER_FILE);
  if (capped.length !== liveChanges.length) liveChanges = capped;
  return writeLedger(activeFileKey, capped);
}

function readLocalMirror(fileKey: string): HistoryChange[] | null {
  try {
    const raw = window.localStorage?.getItem(LOCAL_STORAGE_PREFIX + fileKey);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as { changes?: HistoryChange[] };
    if (!Array.isArray(parsed.changes)) return null;
    return parsed.changes.filter((c) => c && typeof c.id === "string");
  } catch {
    return null;
  }
}

/** Load durable ledger for a connected file. Contoso seed only when store is empty. */
export async function loadHistoryForFile(
  fileKey: string,
): Promise<"disk" | "seed" | "local" | "stale"> {
  // Finish the previous file's debounced write before switching keys.
  await flushPendingPersist();

  const key = (fileKey || "default").trim() || "default";
  const generation = ++loadGeneration;
  activeFileKey = key;
  // Drop prior rows immediately — otherwise recordHistoryChange / schedulePersist
  // during the await can stamp the old ledger under the new file key.
  // Keep Contoso seed off while loading so the UI does not flash DEMO rows.
  loadingHistory = true;
  showingSeed = false;
  liveChanges = [];
  cancelPendingPersist();
  notifyLedgerListeners();

  let loaded: HistoryChange[] | null = null;
  let origin: "disk" | "local" = "disk";

  if (persistBridge) {
    try {
      loaded = await persistBridge.load(key);
      origin = "disk";
      // null means bridge unavailable (browser demo) — try local mirror next.
      // [] means durable store empty — still allow local mirror for demos.
    } catch {
      loaded = null;
    }
  }
  if (generation !== loadGeneration) {
    // Abandoned load: drop any mid-await persist snapshots for this attempt.
    // Newer load owns loadingHistory — leave it alone.
    cancelPendingPersist();
    return "stale";
  }

  if (!loaded || loaded.length === 0) {
    const mirror = readLocalMirror(key);
    if (mirror && mirror.length) {
      loaded = mirror;
      origin = "local";
    }
  }
  if (generation !== loadGeneration) {
    cancelPendingPersist();
    return "stale";
  }

  // Drop mid-load pending snapshots before applying disk/seed so they cannot
  // overwrite the authoritative ledger after this function returns.
  cancelPendingPersist();
  loadingHistory = false;

  if (loaded && loaded.length) {
    showingSeed = false;
    liveChanges = loaded.slice(0, MAX_HISTORY_PER_FILE);
    notifyLedgerListeners();
    return origin;
  }

  showingSeed = true;
  liveChanges = [];
  notifyLedgerListeners();
  return "seed";
}

export function recordHistoryChange(input: HistoryRecordInput): HistoryChange {
  if (loadingHistory) {
    // Keep loadingHistory set so schedulePersist cannot write until load finishes.
    // Mid-load rows stay ephemeral; load apply replaces liveChanges from disk/seed.
    showingSeed = false;
  } else if (showingSeed) {
    showingSeed = false;
    liveChanges = [];
  }
  const version = input.version ?? nextVersionFor(input.objectKey);
  const change: HistoryChange = {
    id: nextChangeId(),
    objectKey: input.objectKey,
    title: input.title,
    description: input.description,
    kind: input.kind,
    source: input.source,
    sourceLabel: SOURCE_LABELS[input.source],
    status: input.status || "modified",
    version,
    at: input.at || new Date().toISOString(),
    author: input.author || (input.source === "ai" ? "Rune" : "You"),
    changes: {
      diff: input.diff || "  (no expression diff)",
      properties: input.properties || [],
    },
    impact: input.impact || { dependsOn: [], affected: [] },
    validation: input.validation || {
      tests: "Not run offline",
      standards: "—",
    },
    detailsExtra: {
      changeId: "",
      project: activeFileKey,
      ...(input.detailsExtra || {}),
    },
  };
  change.detailsExtra.changeId = change.id;
  liveChanges = [change, ...liveChanges].slice(0, MAX_HISTORY_PER_FILE);
  schedulePersist();
  notifyLedgerListeners();
  return change;
}

export function recordHistoryBatch(
  inputs: HistoryRecordInput[],
  meta: { title: string; description?: string; source?: ChangeSource },
): HistoryChange {
  const labels = inputs.map((input) => `${input.title} (${input.kind})`);
  return recordHistoryChange({
    objectKey: "batch:" + activeFileKey,
    title: meta.title,
    description: meta.description || `Committed ${inputs.length} changes`,
    kind: "multi",
    source: meta.source || "manual",
    status: "modified",
    diff: labels.map((line) => `• ${line}`).join("\n") || "  (empty batch)",
    properties: [{ name: "Members", before: "—", after: String(inputs.length) }],
    detailsExtra: {
      members: labels.join(" | "),
    },
    impact: {
      dependsOn: [],
      affected: inputs.map((i) => i.title),
    },
  });
}

export function versionsForObject(objectKey: string): ObjectVersion[] {
  if (showingSeed) {
    return DEMO_OBJECT_VERSIONS[objectKey] || [];
  }
  const related = liveChanges.filter((c) => c.objectKey === objectKey);
  if (!related.length) return [];
  return related.map((c, index) => ({
    version: c.version,
    title: c.description || c.title,
    at: c.at,
    sourceLabel: c.sourceLabel,
    kindLabel: KIND_LABELS[c.kind] || c.kind,
    current: index === 0,
    checkpoint: c.kind === "restore",
    changeId: c.id,
  }));
}

export function findChange(id: string): HistoryChange | undefined {
  return getLedgerChanges().find((c) => c.id === id);
}

export function changesForObject(objectKey: string): HistoryChange[] {
  return getLedgerChanges().filter((c) => c.objectKey === objectKey);
}

export function filterChanges(
  query: string,
  filter: SourceFilter,
  list: HistoryChange[] = getLedgerChanges(),
): HistoryChange[] {
  const q = query.trim().toLowerCase();
  return list.filter((c) => {
    if (!sourceFilterMatches(filter, c.source)) return false;
    if (!q) return true;
    return (
      c.title.toLowerCase().includes(q) ||
      c.description.toLowerCase().includes(q) ||
      c.sourceLabel.toLowerCase().includes(q) ||
      c.kind.toLowerCase().includes(q)
    );
  });
}

export function formatHistoryGroupLabel(iso: string): string {
  try {
    const day = new Intl.DateTimeFormat("en-US", {
      month: "long",
      day: "numeric",
      timeZone: "America/New_York",
    }).format(new Date(iso));
    return `Today · ${day}`;
  } catch {
    return "Today";
  }
}

export function groupChangesByDay(list: HistoryChange[]): { label: string; items: HistoryChange[] }[] {
  const map = new Map<string, HistoryChange[]>();
  for (const c of list) {
    const key = formatHistoryGroupLabel(c.at);
    const bucket = map.get(key) || [];
    bucket.push(c);
    map.set(key, bucket);
  }
  return [...map.entries()].map(([label, items]) => ({ label, items }));
}
