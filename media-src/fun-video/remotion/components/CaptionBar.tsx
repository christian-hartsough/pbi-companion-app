import React from "react";
import {colors, fontMono} from "../theme";

export const CaptionBar: React.FC<{text: string; compact?: boolean}> = ({text, compact}) => {
  if (!text) return null;
  return (
    <div
      style={{
        position: "absolute",
        left: compact ? 24 : 48,
        right: compact ? 24 : 48,
        bottom: compact ? 28 : 36,
        zIndex: 30,
        pointerEvents: "none",
        background: "rgba(11,18,26,0.82)",
        border: `1px solid ${colors.hairline}`,
        borderLeft: `3px solid ${colors.accent}`,
        borderRadius: 4,
        padding: compact ? "8px 12px" : "10px 16px",
        fontFamily: fontMono,
        fontSize: compact ? 16 : 18,
        letterSpacing: "0.01em",
        color: colors.frost,
        lineHeight: 1.35,
      }}
    >
      {text}
    </div>
  );
};
