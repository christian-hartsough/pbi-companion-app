import React from "react";
import {interpolate, useCurrentFrame} from "remotion";
import {MarketingShell} from "../../components/MarketingShell";
import {FadeUp} from "../../components/FadeUp";
import {colors, fontMono, radius} from "../../theme";

export const Problem: React.FC = () => {
  const frame = useCurrentFrame();
  const shake = Math.sin(frame * 1.6) * (frame < 20 ? 2 : 0.3);
  return (
    <MarketingShell kicker="The scary question">
      <FadeUp>
        <h1 style={{fontSize: 52, letterSpacing: "-0.04em", margin: "0 0 28px", maxWidth: 900}}>
          A live report. An eager assistant. What could go wrong.
        </h1>
      </FadeUp>
      <div
        style={{
          transform: `translateX(${shake}px)`,
          display: "grid",
          gridTemplateColumns: "1fr 1fr",
          gap: 12,
          maxWidth: 920,
        }}
      >
        {["Revenue YTD", "Margin %", "Units", "Top product"].map((title, i) => (
          <FadeUp key={title} delay={6 + i * 6}>
            <div
              style={{
                background: colors.panel,
                border: `1px solid ${i < 2 ? colors.danger : colors.hairline}`,
                borderRadius: radius.md,
                padding: 18,
              }}
            >
              <div style={{color: colors.inkMuted, fontSize: 13}}>{title}</div>
              <div
                style={{
                  fontSize: 36,
                  fontWeight: 700,
                  marginTop: 8,
                  color: i < 2 ? colors.danger : colors.inkMuted,
                  fontFamily: fontMono,
                  fontFeatureSettings: '"tnum"',
                }}
              >
                {i < 2 ? "???" : "—"}
              </div>
            </div>
          </FadeUp>
        ))}
      </div>
    </MarketingShell>
  );
};
