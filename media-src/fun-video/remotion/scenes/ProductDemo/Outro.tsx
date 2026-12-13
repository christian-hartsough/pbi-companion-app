import React from "react";
import {MarketingShell} from "../../components/MarketingShell";
import {FadeUp} from "../../components/FadeUp";
import {Logo} from "../../components/Logo";
import {colors, GITHUB_SHORT} from "../../theme";

export const Outro: React.FC = () => {
  return (
    <MarketingShell>
      <div style={{display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", height: "100%", textAlign: "center"}}>
        <FadeUp>
          <Logo size={96} />
          <div style={{fontSize: 22, color: colors.inkMuted, margin: "18px 0 20px"}}>Rune</div>
          <div
            style={{
              fontSize: 34,
              fontWeight: 700,
              letterSpacing: "-0.03em",
              color: colors.accentStrong,
            }}
          >
            {GITHUB_SHORT}
          </div>
        </FadeUp>
      </div>
    </MarketingShell>
  );
};
