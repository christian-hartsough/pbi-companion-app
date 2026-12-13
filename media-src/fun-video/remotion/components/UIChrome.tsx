import React from "react";
import {Img, staticFile} from "remotion";
import {colors, fonts, radius, stages, type StageName} from "../theme";
import {Logo} from "./Logo";

const ICONS: Record<StageName, React.ReactNode> = {
  Standards: (
    <svg width="12" height="12" viewBox="0 0 16 16">
      <path d="M3 3.5h10v2H3zm0 3.5h10v2H3zm0 3.5h7v2H3z" fill="currentColor" />
    </svg>
  ),
  Model: (
    <svg width="12" height="12" viewBox="0 0 16 16">
      <path
        d="M3 4h4v3H3zm6 0h4v3H9zM3 9h4v3H3zm6 0h4v3H9z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.3"
      />
    </svg>
  ),
  Code: (
    <svg width="12" height="12" viewBox="0 0 16 16">
      <path
        d="M5.5 4.5 2.5 8l3 3.5M10.5 4.5l3 3.5-3 3.5M9 3.5 7 12.5"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.3"
        strokeLinecap="round"
      />
    </svg>
  ),
  History: (
    <svg width="12" height="12" viewBox="0 0 16 16">
      <path
        d="M8 3.2a4.8 4.8 0 1 1-4.5 3.2"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.3"
        strokeLinecap="round"
      />
      <path
        d="M3.2 3.5v2.8H6M8 5.5V8l2 1.2"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.3"
        strokeLinecap="round"
      />
    </svg>
  ),
  Canvas: (
    <svg width="12" height="12" viewBox="0 0 16 16">
      <rect x="2.5" y="3" width="11" height="10" rx="1.5" fill="none" stroke="currentColor" strokeWidth="1.3" />
      <path
        d="M5 10.5 7.2 7.8 9 9.5 11.2 6.5"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.3"
        strokeLinecap="round"
      />
    </svg>
  ),
  Health: (
    <svg width="12" height="12" viewBox="0 0 16 16">
      <path
        d="M2.5 8h2.2l1.2-3.2L8.5 12l1.5-4H13.5"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.3"
        strokeLinecap="round"
      />
    </svg>
  ),
};

export const UIChrome: React.FC<{
  activeStage?: StageName;
  fileName?: string;
  children: React.ReactNode;
  dock?: React.ReactNode;
  takeover?: boolean;
  compact?: boolean;
}> = ({
  activeStage = "Code",
  fileName = "Contoso Sales.pbix",
  children,
  dock,
  takeover,
  compact,
}) => {
  return (
    <div
      style={{
        position: "absolute",
        inset: compact ? 18 : 28,
        display: "flex",
        flexDirection: "column",
        background: colors.canvas,
        border: `1px solid ${colors.hairlineStrong}`,
        borderRadius: 10,
        overflow: "hidden",
        boxShadow: `0 24px 64px ${colors.shadow}`,
        fontFamily: fonts.body,
        color: colors.ink,
      }}
    >
      <header
        style={{
          display: "grid",
          gridTemplateColumns: "minmax(0,1fr) minmax(0,auto) minmax(0,1fr)",
          alignItems: "center",
          minHeight: 52,
          padding: "0 12px",
          background: colors.panel,
          borderBottom: `1px solid ${colors.hairline}`,
          columnGap: 10,
          flexShrink: 0,
        }}
      >
        <div style={{display: "flex", alignItems: "center", gap: 10, minWidth: 0}}>
          <Logo size={32} />
          <div style={{display: "flex", flexDirection: "column", gap: 1}}>
            <div style={{fontSize: 15, fontWeight: 600, letterSpacing: "0.02em"}}>Rune</div>
            <div style={{fontSize: 12, color: colors.accentStrong}}>Ready</div>
          </div>
          <div style={{display: "flex", alignItems: "center", gap: 8, minWidth: 0}}>
            <span
              style={{
                width: 8,
                height: 8,
                borderRadius: "50%",
                background: colors.success,
                boxShadow: `0 0 8px ${colors.success}`,
                flexShrink: 0,
              }}
            />
            <span style={{fontSize: 12, color: colors.inkMuted}}>Connected</span>
            <span
              style={{
                fontSize: 12,
                padding: "4px 10px",
                border: `1px solid ${colors.hairline}`,
                borderRadius: radius.sm,
                background: colors.steel,
                whiteSpace: "nowrap",
              }}
            >
              {fileName} ▾
            </span>
          </div>
        </div>
        <nav style={{display: "flex", gap: 2, justifyContent: "center"}}>
          {stages.map((name) => {
            const on = name === activeStage && !takeover;
            return (
              <span
                key={name}
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 5,
                  fontSize: 12,
                  padding: "5px 9px",
                  borderRadius: radius.sm,
                  border: `1px solid ${on ? colors.accent : "transparent"}`,
                  background: on ? colors.accentSoft : "transparent",
                  color: on ? colors.ink : colors.inkMuted,
                  fontWeight: on ? 600 : 400,
                }}
              >
                <span style={{color: on ? colors.accentStrong : "inherit", display: "inline-flex"}}>
                  {ICONS[name]}
                </span>
                {name}
              </span>
            );
          })}
        </nav>
        <div style={{justifySelf: "end"}}>
          <span
            style={{
              display: "inline-grid",
              placeItems: "center",
              width: 32,
              height: 32,
              border: `1px solid ${colors.hairline}`,
              borderRadius: radius.sm,
              color: colors.inkMuted,
            }}
          >
            <svg width="16" height="16" viewBox="0 0 24 24">
              <path
                fill="currentColor"
                d="M19.14 12.94c.04-.31.06-.63.06-.94s-.02-.63-.06-.94l2.03-1.58a.5.5 0 0 0 .12-.64l-1.92-3.32a.5.5 0 0 0-.6-.22l-2.39.96a7.07 7.07 0 0 0-1.63-.94l-.36-2.54A.5.5 0 0 0 13.9 2h-3.8a.5.5 0 0 0-.49.42l-.36 2.54c-.58.22-1.13.53-1.63.94l-2.39-.96a.5.5 0 0 0-.6.22L2.71 8.48a.5.5 0 0 0 .12.64l2.03 1.58c-.04.31-.06.63-.06.94s.02.63.06.94L2.83 14.58a.5.5 0 0 0-.12.64l1.92 3.32c.14.24.43.34.68.22l2.39-.96c.5.41 1.05.72 1.63.94l.36 2.54c.05.24.26.42.49.42h3.8c.24 0 .44-.18.49-.42l.36-2.54c.58-.22 1.13-.53 1.63-.94l2.39.96c.25.12.54.02.68-.22l1.92-3.32a.5.5 0 0 0-.12-.64l-2.03-1.58zM12 15.5A3.5 3.5 0 1 1 12 8.5a3.5 3.5 0 0 1 0 7z"
              />
            </svg>
          </span>
        </div>
      </header>
      <div style={{display: "flex", flex: 1, minHeight: 0}}>
        {!takeover && (
          <aside
            style={{
              width: compact ? 240 : 320,
              flexShrink: 0,
              background: colors.panel,
              borderRight: `1px solid ${colors.hairline}`,
              display: "flex",
              flexDirection: "column",
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 8,
                padding: "8px 10px",
                borderBottom: `1px solid ${colors.hairline}`,
              }}
            >
              <Img
                src={staticFile("images/rune-mascot-dock.png")}
                style={{width: 28, height: 32, objectFit: "contain"}}
              />
              <span style={{fontSize: 12, color: colors.inkMuted, flex: 1}}>Permissions · Skills</span>
            </div>
            <div style={{flex: 1, padding: 12, overflow: "hidden"}}>
              {dock ?? (
                <div style={{display: "flex", gap: 8, alignItems: "flex-start"}}>
                  <Img
                    src={staticFile("images/rune-mascot-dock.png")}
                    style={{width: 28, height: 32, objectFit: "contain"}}
                  />
                  <div
                    style={{
                      background: colors.canvas,
                      border: `1px solid ${colors.hairline}`,
                      borderRadius: 8,
                      padding: "8px 12px",
                      fontSize: 13,
                      lineHeight: 1.4,
                    }}
                  >
                    Rune online, staff charged. What can I help you transmute today?
                  </div>
                </div>
              )}
            </div>
            <div
              style={{
                padding: 10,
                borderTop: `1px solid ${colors.hairline}`,
                display: "flex",
                gap: 8,
              }}
            >
              <div
                style={{
                  flex: 1,
                  padding: "8px 10px",
                  borderRadius: radius.sm,
                  border: `1px solid ${colors.hairline}`,
                  color: colors.inkMuted,
                  fontSize: 13,
                }}
              >
                Talk to Rune, then press Enter
              </div>
              <div
                style={{
                  width: 36,
                  height: 32,
                  borderRadius: radius.sm,
                  background: colors.accentSoft,
                  border: `1px solid ${colors.accent}`,
                }}
              />
            </div>
          </aside>
        )}
        <div style={{flex: 1, minWidth: 0, background: colors.canvas, position: "relative"}}>
          {children}
        </div>
      </div>
    </div>
  );
};
