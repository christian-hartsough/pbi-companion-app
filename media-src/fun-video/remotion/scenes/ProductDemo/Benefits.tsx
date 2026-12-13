import React from "react";
import {MarketingShell} from "../../components/MarketingShell";
import {FadeUp} from "../../components/FadeUp";
import {colors} from "../../theme";

const ROWS = [
  {k: "Ask first", v: "Approval sits in the chat. Writes wait on your click."},
  {k: "Show the work", v: "Steps, formula, fingerprint. No mystery box."},
  {k: "Walk it back", v: "Undo is in the product. Proven on a throwaway model."},
];

export const Benefits: React.FC = () => {
  return (
    <MarketingShell kicker="You stay in charge">
      <div>
        {ROWS.map((r, i) => (
          <FadeUp key={r.k} delay={4 + i * 8}>
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "280px 1fr",
                gap: 24,
                padding: "18px 0",
                borderBottom: `1px solid ${colors.hairline}`,
              }}
            >
              <div style={{fontSize: 28, fontWeight: 700, letterSpacing: "-0.03em", color: colors.accentStrong}}>
                {r.k}
              </div>
              <div style={{fontSize: 22, color: colors.ink, alignSelf: "center"}}>{r.v}</div>
            </div>
          </FadeUp>
        ))}
      </div>
    </MarketingShell>
  );
};
