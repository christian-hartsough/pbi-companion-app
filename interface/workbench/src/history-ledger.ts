/** Contoso demo change ledger for the History stage + Code inspect History tab.
 * All inspector payloads are local — no API calls.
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

export function findChange(id: string): HistoryChange | undefined {
  return DEMO_HISTORY_CHANGES.find((c) => c.id === id);
}

export function changesForObject(objectKey: string): HistoryChange[] {
  return DEMO_HISTORY_CHANGES.filter((c) => c.objectKey === objectKey);
}

export function filterChanges(
  query: string,
  filter: SourceFilter,
  list: HistoryChange[] = DEMO_HISTORY_CHANGES,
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
