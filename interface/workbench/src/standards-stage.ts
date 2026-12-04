/** Standards stage: editable per-section library (not wired to policy). */

import { $ } from "./dom";
import {
  STANDARDS_SECTION_LABELS,
  STANDARDS_SECTIONS,
  type StandardsSectionId,
} from "./workbench-types";
import {
  assertDemoWrite,
  setStatus,
  standardsDrafts,
  standardsSection,
  setStandardsSection,
} from "./workbench-runtime";
import { recordHistoryChange } from "./history-ledger";

export function isStandardsSection(value: string): value is StandardsSectionId {
  return (STANDARDS_SECTIONS as string[]).includes(value);
}





export function selectStandardsSection(id: StandardsSectionId) {
  const editor = $("standards-editor") as HTMLTextAreaElement | null;
  if (editor) standardsDrafts[standardsSection] = editor.value;
  setStandardsSection(id);
  document.querySelectorAll<HTMLButtonElement>(".standards-section-nav [data-std-section]").forEach((btn) => {
    const section = btn.getAttribute("data-std-section");
    if (section === id) btn.setAttribute("aria-current", "true");
    else btn.removeAttribute("aria-current");
  });
  const label = $("standards-section-label");
  if (label) label.textContent = STANDARDS_SECTION_LABELS[id];
  if (editor) editor.value = standardsDrafts[id];
}

export function wireStandardsEditor() {
  const editor = $("standards-editor") as HTMLTextAreaElement | null;
  if (editor) editor.value = standardsDrafts[standardsSection];
  const label = $("standards-section-label");
  if (label) label.textContent = STANDARDS_SECTION_LABELS[standardsSection];

  document.querySelectorAll<HTMLButtonElement>(".standards-section-nav [data-std-section]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const section = btn.getAttribute("data-std-section") || "";
      if (isStandardsSection(section)) selectStandardsSection(section);
    });
  });
  editor?.addEventListener("input", () => {
    standardsDrafts[standardsSection] = editor.value;
  });
  editor?.addEventListener("change", () => {
    const section = standardsSection;
    const text = editor.value;
    standardsDrafts[section] = text;
    if (!assertDemoWrite("save standards history", { chat: false })) return;
    recordHistoryChange({
      objectKey: "standards:" + section,
      title: STANDARDS_SECTION_LABELS[section] || section,
      description: "Updated standards text",
      kind: "standards",
      source: "manual",
      status: "modified",
      diff: text
        .split("\n")
        .slice(0, 12)
        .map((line) => "  " + line)
        .join("\n"),
      properties: [{ name: "Section", before: section, after: section }],
      validation: { tests: "—", standards: "Draft saved locally" },
    });
  });
}
