import React from "react";
import {interpolate, useCurrentFrame} from "remotion";
import {UIChrome} from "../../components/UIChrome";
import {colors, fontMono, fontSans, radius, sample} from "../../theme";

export const CoreCode: React.FC = () => {
  const frame = useCurrentFrame();
  const chars = Math.round(
    interpolate(frame, [6, 90], [24, sample.formula.length], {extrapolateRight: "clamp"}),
  );
  const shown = sample.formula.slice(0, chars);
  const showModel = frame > 140;
  return (
    <UIChrome
      activeStage={showModel ? "Model" : "Code"}
      dock={
        <div style={{fontFamily: fontSans, fontSize: 13, color: colors.inkMuted}}>
          <div style={{marginBottom: 10, color: colors.ink}}>Need a measure? I&rsquo;ll draft it here.</div>
          You keep the pen. Apply when you like it.
        </div>
      }
    >
      {showModel ? (
        <div
          style={{
            position: "relative",
            height: "100%",
            backgroundImage: "radial-gradient(rgba(0,200,230,0.14) 1px, transparent 1px)",
            backgroundSize: "18px 18px",
            fontFamily: fontSans,
          }}
        >
          <svg style={{position: "absolute", inset: 0}} viewBox="0 0 900 700">
            <line x1="260" y1="210" x2="430" y2="300" stroke={colors.accent} strokeWidth="2" />
            <line x1="640" y1="210" x2="500" y2="300" stroke={colors.accent} strokeWidth="2" />
          </svg>
          {[
            {label: "Dim Date", kind: "Dim", x: 160, y: 80},
            {label: "Dim Product", kind: "Dim", x: 540, y: 80},
            {label: "Fact Sales", kind: "Fact", x: 340, y: 250, selected: true},
          ].map((n) => (
            <div
              key={n.label}
              style={{
                position: "absolute",
                left: n.x,
                top: n.y,
                width: 168,
                background: colors.panel,
                border: `1px solid ${n.selected ? colors.accent : colors.hairlineStrong}`,
                borderRadius: radius.md,
                boxShadow: n.selected ? `0 0 16px ${colors.accentMid}` : "none",
              }}
            >
              <div style={{padding: "8px 10px", fontSize: 13}}>
                <span style={{fontSize: 10, color: colors.accentStrong, marginRight: 8}}>{n.kind}</span>
                <strong>{n.label}</strong>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div style={{display: "flex", height: "100%", fontFamily: fontSans}}>
          <div style={{flex: 1, display: "flex", flexDirection: "column"}}>
            <div
              style={{
                padding: "8px 12px",
                background: colors.steel,
                borderBottom: `1px solid ${colors.hairline}`,
                color: colors.accentStrong,
                fontSize: 13,
                display: "flex",
                justifyContent: "space-between",
              }}
            >
              <span>{sample.measure}</span>
              <span style={{color: colors.success}}>Standards: good</span>
            </div>
            <pre
              style={{
                flex: 1,
                margin: 0,
                padding: 16,
                fontFamily: fontMono,
                fontSize: 16,
                color: colors.frost,
                background: colors.obsidian,
              }}
            >
              {shown}
              <span style={{color: colors.accentStrong}}>|</span>
            </pre>
          </div>
          <aside
            style={{
              width: 220,
              borderLeft: `1px solid ${colors.hairline}`,
              background: colors.panel,
              padding: 12,
              fontSize: 13,
            }}
          >
            <div style={{color: colors.inkMuted, marginBottom: 8}}>Calculations</div>
            {["Sales Amount", "Total Qty", "Margin %", "YTD Sales"].map((name, i) => (
              <div
                key={name}
                style={{
                  padding: "6px 8px",
                  borderRadius: radius.sm,
                  background: i === 0 ? colors.accentSoft : "transparent",
                  border: i === 0 ? `1px solid ${colors.accent}` : "1px solid transparent",
                  marginBottom: 4,
                }}
              >
                {name}
              </div>
            ))}
          </aside>
        </div>
      )}
    </UIChrome>
  );
};
