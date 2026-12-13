import React from "react";
import {interpolate, useCurrentFrame} from "remotion";
import {UIChrome} from "../../components/UIChrome";
import {FadeUp} from "../../components/FadeUp";
import {colors, fontSans, radius} from "../../theme";

const ROWS = [
  {title: "Update [Sales Amount]", when: "Today 14:02", source: "AI"},
  {title: "Rename [Qty] display", when: "Today 13:40", source: "Manual"},
  {title: "Comment on Margin %", when: "Yesterday", source: "Local"},
];

export const Payoff: React.FC = () => {
  const frame = useCurrentFrame();
  const undone = frame > 240;
  const value = undone ? "6" : "2";
  const flash = interpolate(frame, [240, 255, 280], [0, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const showUndo = frame > 150;
  return (
    <UIChrome activeStage="History" fileName={showUndo ? "Throwaway.pbix" : "Contoso Sales.pbix"}>
      {showUndo ? (
        <div style={{padding: 36, fontFamily: fontSans, position: "relative", height: "100%"}}>
          <div style={{position: "absolute", inset: 0, background: colors.success, opacity: flash * 0.12}} />
          <div style={{color: colors.inkMuted, fontSize: 13, marginBottom: 8}}>Throwaway · [Test Value 2]</div>
          <div style={{fontSize: 72, fontWeight: 700, fontFeatureSettings: '"tnum"', letterSpacing: "-0.04em"}}>
            {value}
          </div>
          <div style={{marginTop: 12, color: undone ? colors.success : colors.warningInk, fontSize: 16}}>
            {undone ? "Restored to 6" : "Was 6 · now 2 after the approved update"}
          </div>
          <div
            style={{
              marginTop: 24,
              maxWidth: 420,
              padding: 14,
              borderRadius: radius.md,
              border: `1px solid ${colors.success}`,
              background: "rgba(62,207,142,0.12)",
            }}
          >
            <strong>Undo</strong>
            <div style={{color: colors.inkMuted, fontSize: 13, marginTop: 6, lineHeight: 1.4}}>
              Demonstrated on a throwaway model. If Desktop changed underneath, undo refuses.
            </div>
          </div>
        </div>
      ) : (
        <div style={{display: "flex", height: "100%", fontFamily: fontSans}}>
          <div style={{flex: 1, padding: 16, borderRight: `1px solid ${colors.hairline}`}}>
            <h2 style={{margin: "0 0 12px", fontSize: 18}}>Change Log</h2>
            <div style={{display: "flex", gap: 6, marginBottom: 12}}>
              {["All", "Manual", "AI", "Local"].map((c, i) => (
                <span
                  key={c}
                  style={{
                    fontSize: 12,
                    padding: "4px 10px",
                    borderRadius: 99,
                    border: `1px solid ${i === 0 ? colors.accent : colors.hairline}`,
                    background: i === 0 ? colors.accentSoft : "transparent",
                  }}
                >
                  {c}
                </span>
              ))}
            </div>
            {ROWS.map((row, i) => (
              <FadeUp key={row.title} delay={4 + i * 7}>
                <div
                  style={{
                    padding: "12px 14px",
                    borderRadius: radius.md,
                    border: `1px solid ${i === 0 ? colors.accent : colors.hairline}`,
                    background: i === 0 ? colors.accentSoft : colors.panel,
                    marginBottom: 8,
                  }}
                >
                  <div style={{display: "flex", justifyContent: "space-between", fontSize: 13}}>
                    <strong>{row.title}</strong>
                    <span style={{color: colors.inkMuted}}>{row.when}</span>
                  </div>
                  <div style={{fontSize: 12, color: colors.inkMuted, marginTop: 4}}>{row.source}</div>
                </div>
              </FadeUp>
            ))}
          </div>
          <aside style={{width: 300, padding: 16, background: colors.panel}}>
            <div style={{display: "flex", gap: 8, marginBottom: 12, fontSize: 12}}>
              {["Changes", "Impact", "Validation", "Details"].map((t, i) => (
                <span key={t} style={{color: i === 0 ? colors.accentStrong : colors.inkMuted, fontWeight: i === 0 ? 600 : 400}}>
                  {t}
                </span>
              ))}
            </div>
            <p style={{fontSize: 13, color: colors.inkMuted, lineHeight: 1.45}}>
              Expression on [Sales Amount] updated. Contoso demo ledger — no live API call.
            </p>
          </aside>
        </div>
      )}
    </UIChrome>
  );
};
