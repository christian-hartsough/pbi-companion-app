/**
 * Demo permission helpers for the Rune workbench dock.
 * Full data access gates Current Result separately; these helpers cover
 * Read only ↔ Auto approve mutual exclusion and demo write gating.
 */

export type RunePermissions = {
  readOnly: boolean;
  autoApprove: boolean;
  fullDataAccess: boolean;
};

export type CalcKeyParts = {
  id: string;
  kind: "measure" | "column";
};

/** Read only and Auto approve cannot both be on. Prefer the toggle just set. */
export function applyPermissionPatch(
  current: RunePermissions,
  partial: Partial<RunePermissions>,
): RunePermissions {
  const next: RunePermissions = { ...current, ...partial };
  if (typeof partial.readOnly === "boolean" && partial.readOnly) {
    next.autoApprove = false;
  } else if (typeof partial.autoApprove === "boolean" && partial.autoApprove) {
    next.readOnly = false;
  } else if (next.readOnly && next.autoApprove) {
    // Safer default if both arrive true without a clear last toggle.
    next.autoApprove = false;
  }
  return next;
}

/** Demo schema / Apply / history-recording paths respect Read only. */
export function demoWritesAllowed(perms: Pick<RunePermissions, "readOnly">): boolean {
  return !perms.readOnly;
}

export function demoWriteBlockedMessage(action = "write"): string {
  return "Read only on — turn off Read only to " + action;
}

/** Object key for Code inspect History / live ledger rows. */
export function historyObjectKeyForCalc(calc: CalcKeyParts | null | undefined): string {
  if (!calc) return "measure:draft";
  return (calc.kind === "column" ? "column:" : "measure:") + calc.id;
}

/** Toolbelt tools that mutate the draft, local storage, or record history. */
export const FORMULA_TOOLS_THAT_WRITE = [
  "remove-comments",
  "enforce-standards",
  "comment-code",
  "document",
  "save-snippet",
] as const;

export type FormulaWriteToolId = (typeof FORMULA_TOOLS_THAT_WRITE)[number];

export function formulaToolWrites(tool: string): tool is FormulaWriteToolId {
  return (FORMULA_TOOLS_THAT_WRITE as readonly string[]).includes(tool);
}
