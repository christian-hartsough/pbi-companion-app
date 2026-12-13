import React from "react";
import {interpolate, useCurrentFrame} from "remotion";
import {UIChrome} from "../../components/UIChrome";
import {colors, fontMono, fontSans, radius, sample} from "../../theme";

export const CoreAsk: React.FC = () => {
  const frame = useCurrentFrame();
  const approved = frame > 200;
  const pulse = interpolate(frame, [180, 200], [1, 0.94], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const outline = frame > 24 && frame < 210;
  return (
    <UIChrome
      activeStage="Code"
      dock={
        <div style={{fontFamily: fontSans, fontSize: 13}}>
          <div style={{display: "flex", marginBottom: 10}}>
            <div
              style={{
                marginLeft: "auto",
                background: colors.accentSoft,
                borderRadius: 8,
                padding: "8px 10px",
                maxWidth: 230,
              }}
            >
              Rewrite Sales Amount as DIVIDE of sales over quantity.
            </div>
          </div>
          <div
            style={{
              border: `2px solid ${colors.accentStrong}`,
              borderRadius: radius.md,
              padding: 12,
              background: colors.panel,
              boxShadow: outline ? `0 0 0 6px ${colors.accentMid}` : "none",
            }}
          >
            <h3 style={{margin: "0 0 6px", fontSize: 15}}>Approve this change?</h3>
            <p style={{margin: "0 0 8px", color: colors.inkMuted, fontSize: 12}}>
              Update measure <strong style={{color: colors.ink}}>[{sample.measure}]</strong> on Contoso Sales.
            </p>
            <pre
              style={{
                margin: 0,
                fontFamily: fontMono,
                fontSize: 11,
                color: colors.accentStrong,
                whiteSpace: "pre-wrap",
              }}
            >
              {sample.formula}
            </pre>
            <p style={{color: colors.inkMuted, fontSize: 11, margin: "8px 0"}}>
              Fingerprint of this exact change: a3f1c0e9b214…
            </p>
            <div style={{display: "flex", gap: 8}}>
              <span
                style={{
                  padding: "6px 16px",
                  background: colors.accentStrong,
                  color: colors.onAccent,
                  borderRadius: radius.sm,
                  transform: `scale(${pulse})`,
                  fontWeight: 600,
                }}
              >
                {approved ? "Approved" : "Approve"}
              </span>
              <span
                style={{
                  padding: "6px 16px",
                  border: `1px solid ${colors.hairline}`,
                  borderRadius: radius.sm,
                  opacity: approved ? 0.4 : 1,
                }}
              >
                Decline
              </span>
            </div>
          </div>
        </div>
      }
    >
      <div style={{padding: 24, fontFamily: fontMono, fontSize: 16, color: colors.inkMuted}}>
        <div style={{color: colors.inkMuted, fontSize: 12, marginBottom: 8}}>Sales Amount · Fact Sales</div>
        <div style={{whiteSpace: "pre-wrap", color: colors.frost}}>{sample.formula}</div>
        <div style={{marginTop: 24, color: approved ? colors.success : colors.warningInk, fontSize: 13, fontFamily: fontSans}}>
          {approved ? "Approved. Then it writes." : "Draft only. Nothing has written yet."}
        </div>
      </div>
    </UIChrome>
  );
};
