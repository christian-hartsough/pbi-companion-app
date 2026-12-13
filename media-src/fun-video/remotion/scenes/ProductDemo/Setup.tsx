import React from "react";
import {Img, interpolate, staticFile, useCurrentFrame} from "remotion";
import {Logo} from "../../components/Logo";
import {FadeUp} from "../../components/FadeUp";
import {colors, fontSans, radius} from "../../theme";

export const Setup: React.FC = () => {
  const frame = useCurrentFrame();
  const glow = interpolate(frame, [80, 120], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp"});
  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        background:
          "radial-gradient(120% 80% at 50% -10%, rgba(51,230,255,0.12), transparent 55%), linear-gradient(180deg, #141c28 0%, #0b121a 48%, #1e2936 100%)",
        fontFamily: fontSans,
        color: colors.ink,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <div
        style={{
          width: 820,
          background: colors.panel,
          border: `1px solid ${colors.hairline}`,
          borderRadius: 10,
          padding: 28,
          boxShadow: `0 20px 50px ${colors.shadow}`,
        }}
      >
        <div style={{display: "flex", gap: 22, alignItems: "center", marginBottom: 22}}>
          <Img src={staticFile("images/rune-mascot-greet.png")} style={{width: 140, height: 130, objectFit: "contain"}} />
          <div>
            <div style={{display: "flex", alignItems: "center", gap: 10, marginBottom: 6}}>
              <Logo size={28} />
              <h2 style={{margin: 0, fontSize: 28}}>Hi — I&rsquo;m Rune</h2>
            </div>
            <p style={{margin: 0, color: colors.inkMuted, fontSize: 15}}>
              Your governed AI companion for Power BI Desktop. Pick a path to begin.
            </p>
          </div>
        </div>
        <div style={{fontSize: 13, color: colors.inkMuted, marginBottom: 8}}>Open Power BI projects</div>
        <FadeUp delay={8}>
          <div
            style={{
              padding: "12px 14px",
              borderRadius: radius.md,
              border: `1px solid ${colors.accent}`,
              background: colors.accentSoft,
              marginBottom: 8,
            }}
          >
            Contoso Sales.pbix
          </div>
        </FadeUp>
        <div
          style={{
            marginTop: 16,
            textAlign: "center",
            padding: "10px 16px",
            borderRadius: radius.md,
            background: colors.accent,
            color: colors.onAccent,
            fontWeight: 700,
            boxShadow: glow > 0.2 ? `0 0 24px ${colors.accentGlow}` : "none",
          }}
        >
          Launch session
        </div>
      </div>
    </div>
  );
};
