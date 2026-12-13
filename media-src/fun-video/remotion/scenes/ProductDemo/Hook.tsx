import React from "react";
import {Img, interpolate, staticFile, useCurrentFrame} from "remotion";
import {MarketingShell} from "../../components/MarketingShell";
import {FadeUp} from "../../components/FadeUp";
import {Logo} from "../../components/Logo";
import {colors} from "../../theme";

export const Hook: React.FC = () => {
  const frame = useCurrentFrame();
  const y = interpolate(frame, [4, 20], [28, 0], {extrapolateRight: "clamp"});
  return (
    <MarketingShell kicker="Rune · Power BI Desktop">
      <Img
        src={staticFile("images/rune-mascot-full.png")}
        style={{
          position: "absolute",
          right: 40,
          bottom: -40,
          height: 620,
          objectFit: "contain",
          transform: `translateY(${y}px)`,
        }}
      />
      <FadeUp>
        <div style={{display: "flex", alignItems: "center", gap: 14, marginBottom: 18}}>
          <Logo size={56} />
        </div>
        <h1
          style={{
            margin: 0,
            fontSize: 68,
            letterSpacing: "-0.045em",
            lineHeight: 1.05,
            maxWidth: 980,
            fontWeight: 700,
          }}
        >
          The AI that sits next to Desktop
          <span style={{color: colors.accentStrong}}> and waits for you.</span>
        </h1>
      </FadeUp>
    </MarketingShell>
  );
};
