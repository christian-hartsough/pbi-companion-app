import React from "react";
import {AbsoluteFill} from "remotion";
import {colors, fontSans} from "../theme";
import {PaperGrain} from "./PaperGrain";

export const MarketingShell: React.FC<{
  kicker?: string;
  children: React.ReactNode;
}> = ({kicker, children}) => {
  return (
    <AbsoluteFill
      style={{
        background:
          "radial-gradient(80% 70% at 18% 0%, rgba(51,230,255,0.16), transparent 55%), linear-gradient(180deg, #141c28 0%, #0b121a 48%, #0b121a 100%)",
        fontFamily: fontSans,
        color: colors.ink,
      }}
    >
      <div
        style={{
          position: "absolute",
          left: 0,
          top: 0,
          bottom: 0,
          width: 8,
          background: `linear-gradient(180deg, ${colors.accent}, ${colors.teal})`,
        }}
      />
      <PaperGrain opacity={0.07} />
      <div style={{position: "absolute", inset: "72px 80px 96px 88px"}}>
        {kicker && (
          <div
            style={{
              color: colors.accentStrong,
              letterSpacing: "0.16em",
              textTransform: "uppercase",
              fontSize: 14,
              marginBottom: 18,
              fontWeight: 600,
            }}
          >
            {kicker}
          </div>
        )}
        {children}
      </div>
    </AbsoluteFill>
  );
};
