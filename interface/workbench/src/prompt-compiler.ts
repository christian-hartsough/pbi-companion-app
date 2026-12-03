/** Deterministic Canvas prompt compiler (Phase 1). No provider calls. */

import { type DesignSpec, validateDesignSpec } from "./design-spec";

export function compilePrompt(spec: DesignSpec, revisionInstructions = ""): string {
  const s = validateDesignSpec(spec);
  const d = s.dashboard;
  const c = s.canvas;
  const st = s.style;
  const g = s.generation;
  const lines: string[] = [];
  lines.push(`Dashboard objective: ${d.objective || "(unspecified)"}.`);
  lines.push(`Audience: ${d.audience || "(unspecified)"}.`);
  lines.push(`Title: ${d.title}.`);
  if (d.business_subject) lines.push(`Business subject: ${d.business_subject}.`);
  lines.push(
    `Target dimensions: ${c.width}×${c.height} (${c.orientation}), density ${c.density}.`,
  );
  const locked = s.elements.filter((e) => e.locked && e.position);
  if (locked.length) {
    lines.push("Locked layout constraints (preserve positions):");
    for (const e of locked) {
      const p = e.position!;
      lines.push(
        `- ${e.id} (${e.type}) @ x=${p.x.toFixed(3)} y=${p.y.toFixed(3)} ` +
          `w=${p.width.toFixed(3)} h=${p.height.toFixed(3)}: ${e.title}`,
      );
    }
  }
  lines.push("Visual inventory:");
  if (!s.elements.length) {
    lines.push("- (none placed; infer a clean executive layout from the brief)");
  }
  for (const e of s.elements) {
    const measures = e.measure_refs.join(", ") || "(unspecified)";
    const dims = e.dimension_refs.join(", ") || "(unspecified)";
    const pos = e.position
      ? `x=${e.position.x.toFixed(3)} y=${e.position.y.toFixed(3)} w=${e.position.width.toFixed(3)} h=${e.position.height.toFixed(3)}`
      : "unplaced";
    lines.push(
      `- ${e.id}: ${e.type} “${e.title}” purpose=${e.purpose || "n/a"}; ` +
        `measures=[${measures}]; dimensions=[${dims}]; position=${pos}; locked=${!!e.locked}`,
    );
  }
  lines.push(
    `Style: theme=${st.theme}; palette=${st.palette.join(",")}; ` +
      `font=${st.font}; corner_radius=${st.corner_radius}; ` +
      `borders=${st.borders}; shadows=${st.shadows}.`,
  );
  if (st.branding) lines.push(`Branding notes: ${st.branding}.`);
  lines.push(
    s.reference_ids.length
      ? `Reference image ids: ${s.reference_ids.join(", ")}.`
      : "Reference image ids: (none).",
  );
  const rev = revisionInstructions.trim();
  lines.push(`Revision scope: ${rev || "full dashboard concept from current specification"}.`);
  lines.push(
    `Data policy: ${g.data_policy} — use synthetic illustrative values only; ` +
      "never imply live or confidential data.",
  );
  lines.push(`Creative freedom: ${g.creative_freedom}.`);
  if (d.additional_instructions) {
    lines.push(`Additional instructions: ${d.additional_instructions}`);
  }
  lines.push(
    "Output the dashboard visual itself only — no application chrome, window frames, " +
      "or IDE UI. Label concept as illustrative.",
  );
  return lines.join("\n");
}

export function buildBlueprintMarkdown(spec: DesignSpec): string {
  const s = validateDesignSpec(spec);
  const d = s.dashboard;
  const c = s.canvas;
  const st = s.style;
  const lines: string[] = [
    `# Blueprint — ${d.title}`,
    "",
    "> Concept mockup · illustrative data. No Power BI report or model writes.",
    "",
    "## Objective",
    d.objective || "(unspecified)",
    "",
    `**Audience:** ${d.audience || "(unspecified)"}  `,
    `**Subject:** ${d.business_subject || "(unspecified)"}`,
    "",
    "## Page",
    `- Dimensions: ${c.width} × ${c.height} (${c.orientation})`,
    `- Density: ${c.density}`,
    `- Grid: ${c.grid_enabled ? "on" : "off"} (snap=${c.snap_to_grid ? "on" : "off"})`,
    `- Template: ${c.layout_template || "(none)"}`,
    `- Navigation: ${c.navigation_placement || "(unspecified)"}`,
    "",
    "## Style",
    `- Theme: ${st.theme}`,
    `- Palette: ${st.palette.join(", ")}`,
    `- Font: ${st.font}`,
    `- Corner radius: ${st.corner_radius}`,
    "",
    "## Visual inventory",
    "",
    "| ID | Type | Title | Position | Measures | Dimensions | Locked | Notes |",
    "|---|---|---|---|---|---|---|---|",
  ];
  const unresolved: string[] = [];
  const skipMeasureTypes = new Set(["text_insight", "image_logo", "navigation", "container", "slicer"]);
  for (const e of s.elements) {
    const pos = e.position
      ? `${e.position.x.toFixed(2)},${e.position.y.toFixed(2)} ${e.position.width.toFixed(2)}×${e.position.height.toFixed(2)}`
      : "unplaced";
    const measures = e.measure_refs.join(", ") || "—";
    const dims = e.dimension_refs.join(", ") || "—";
    let note = e.purpose || "";
    if (!e.measure_refs.length && !skipMeasureTypes.has(e.type)) {
      unresolved.push(e.id);
      note = (note + "; unresolved measures").replace(/^; /, "");
    }
    lines.push(
      `| \`${e.id}\` | ${e.type} | ${e.title} | ${pos} | ${measures} | ${dims} | ` +
        `${e.locked ? "yes" : "no"} | ${note || "—"} |`,
    );
  }
  lines.push("", "## Implementation notes", "");
  lines.push("- Generated visuals and metrics are **not** validated against live data.");
  lines.push("- Positions come from the local blockout / design spec, not OCR of a mockup image.");
  if (unresolved.length) {
    lines.push(`- Unresolved model references on: ${unresolved.join(", ")}.`);
  } else {
    lines.push("- No unresolved measure slots flagged from the structured inventory.");
  }
  lines.push("- Do not write to the connected Power BI model or report files from Canvas.");
  lines.push("- Phase 1 ends at Approve / Blueprint — Build and Verify (Power BI writes) are deferred.");
  lines.push("");
  return lines.join("\n");
}
