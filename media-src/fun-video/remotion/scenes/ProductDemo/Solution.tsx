import React from "react";
import {MarketingShell} from "../../components/MarketingShell";
import {FadeUp} from "../../components/FadeUp";
import {colors, radius} from "../../theme";

const CHIPS = [
  {title: "Shows the work", body: "Every step lands in chat and in Code."},
  {title: "Asks first", body: "Approve is a click. Writes wait."},
  {title: "Can undo", body: "Demonstrated on a throwaway model."},
];

export const Solution: React.FC = () => {
  return (
    <MarketingShell kicker="The careful wizard">
      <FadeUp>
        <h1 style={{fontSize: 56, letterSpacing: "-0.04em", margin: "0 0 32px"}}>Rune, in three moves.</h1>
      </FadeUp>
      <div style={{display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 16}}>
        {CHIPS.map((c, i) => (
          <FadeUp key={c.title} delay={8 + i * 7}>
            <div
              style={{
                padding: 22,
                minHeight: 180,
                background: colors.panel,
                border: `1px solid ${colors.hairline}`,
                borderTop: `3px solid ${colors.accent}`,
                borderRadius: radius.md,
              }}
            >
              <div style={{color: colors.accentStrong, fontSize: 13, marginBottom: 8}}>0{i + 1}</div>
              <h3 style={{margin: "0 0 8px", fontSize: 24}}>{c.title}</h3>
              <p style={{margin: 0, color: colors.inkMuted, lineHeight: 1.4}}>{c.body}</p>
            </div>
          </FadeUp>
        ))}
      </div>
    </MarketingShell>
  );
};
