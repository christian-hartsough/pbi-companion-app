import React from "react";
import {Img, interpolate, staticFile, useCurrentFrame} from "remotion";
import {UIChrome} from "../../components/UIChrome";
import {FadeUp} from "../../components/FadeUp";
import {colors, fontSans} from "../../theme";

export const Overview: React.FC = () => {
  const frame = useCurrentFrame();
  const glow = interpolate(frame, [0, 16], [0.7, 1], {extrapolateRight: "clamp"});
  return (
    <UIChrome takeover activeStage="Standards">
      <div
        style={{
          position: "absolute",
          inset: 0,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          fontFamily: fontSans,
          background: "radial-gradient(60% 50% at 50% 40%, rgba(51,230,255,0.1), transparent 70%)",
        }}
      >
        <Img
          src={staticFile("images/rune-mascot-full.png")}
          style={{height: 260, objectFit: "contain", opacity: glow}}
        />
        <p style={{margin: "10px 0 16px", fontSize: 22}}>What should we transmute first?</p>
        <div style={{display: "flex", gap: 8, flexWrap: "wrap", justifyContent: "center"}}>
          {["App tour", "Workshop a calc", "Review data model", "Health Check"].map((label, i) => (
            <FadeUp key={label} delay={8 + i * 6}>
              <span
                style={{
                  padding: "8px 14px",
                  border: `1px solid ${colors.hairlineStrong}`,
                  borderRadius: 6,
                  background: colors.panelElevated,
                  fontSize: 14,
                }}
              >
                {label}
              </span>
            </FadeUp>
          ))}
        </div>
      </div>
    </UIChrome>
  );
};
