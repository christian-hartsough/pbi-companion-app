import React from "react";
import {MarketingShell} from "../../components/MarketingShell";
import {FadeUp} from "../../components/FadeUp";
import {colors, radius} from "../../theme";

const CARDS = [
  {title: "Working demo", body: "Built in the open. You can read every decision."},
  {title: "Contoso sample", body: "Demo data only. No invented customers or logos."},
  {title: "No fake awards", body: "No certifications, savings metrics, or installer claims."},
];

export const Differentiator: React.FC = () => {
  return (
    <MarketingShell kicker="Honest, on purpose">
      <FadeUp>
        <h1 style={{fontSize: 48, letterSpacing: "-0.04em", margin: "0 0 28px"}}>What this is. What it isn&rsquo;t.</h1>
      </FadeUp>
      <div style={{display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 16}}>
        {CARDS.map((c, i) => (
          <FadeUp key={c.title} delay={6 + i * 7}>
            <div
              style={{
                padding: 22,
                minHeight: 180,
                background: colors.panel,
                border: `1px solid ${colors.hairline}`,
                borderRadius: radius.md,
              }}
            >
              <h3 style={{margin: "0 0 10px", fontSize: 22}}>{c.title}</h3>
              <p style={{margin: 0, color: colors.inkMuted, lineHeight: 1.45}}>{c.body}</p>
            </div>
          </FadeUp>
        ))}
      </div>
    </MarketingShell>
  );
};
