import React from "react";
import {AbsoluteFill, Img, OffthreadVideo, Sequence, interpolate, staticFile, useCurrentFrame} from "remotion";
import {ConditionalAudio} from "../components/ConditionalAudio";
import {colors, fontSans, sec} from "../theme";

type Clip = {
  id: string;
  duration: number;
  callout?: string;
  from?: number;
  card?: "hook" | "outro";
  ring?: {x: number; y: number; width: number; height: number};
};

/** Frame-accurate cuts of the Playwright take (30 fps). Main total 2250 frames = 75.0 s. */
const MAIN: Clip[] = [
  {id: "hook", duration: 228, card: "hook"},
  {
    id: "greet",
    duration: 173,
    from: 18,
    callout: "Pick the open file. Hit Launch.",
    ring: {x: 700, y: 788, width: 520, height: 43},
  },
  {id: "chat", duration: 243, from: 191, callout: "Ask in plain words."},
  {id: "standards", duration: 279, from: 434, callout: "Your rules, already here."},
  {id: "model", duration: 332, from: 713, callout: "Tables, fields, and the lines."},
  {id: "code", duration: 239, from: 1045, callout: "Rune drafts. Undo if you hate it."},
  {id: "history", duration: 257, from: 1284, callout: "A log you can actually read."},
  {id: "health", duration: 259, from: 1541, callout: "What's in good shape."},
  {id: "outro", duration: 240, card: "outro"},
];

const SHORT: Clip[] = [
  {id: "hook", duration: 228, card: "hook"},
  {id: "model", duration: 270, from: 733, callout: "Tables, fields, and the lines."},
  {id: "code", duration: 210, from: 1045, callout: "Rune drafts. Undo if you hate it."},
  {id: "outro", duration: 195, card: "outro"},
];

export const V5_MAIN_FRAMES = MAIN.reduce((n, c) => n + c.duration, 0);
export const V5_SHORT_FRAMES = SHORT.reduce((n, c) => n + c.duration, 0);

const Callout: React.FC<{text: string; compact?: boolean}> = ({text, compact}) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, 12], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp"});
  const y = interpolate(frame, [0, 12], [16, 0], {extrapolateLeft: "clamp", extrapolateRight: "clamp"});
  if (!text) return null;
  return (
    <>
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          bottom: 0,
          height: compact ? 180 : 220,
          background: "linear-gradient(to top, rgba(8,12,18,0.62), rgba(8,12,18,0))",
          opacity,
          zIndex: 4,
          pointerEvents: "none",
        }}
      />
      <div
        style={{
          position: "absolute",
          left: compact ? 36 : 64,
          right: compact ? 36 : 80,
          bottom: compact ? 40 : 52,
          transform: `translateY(${y}px)`,
          opacity,
          zIndex: 5,
          fontFamily: fontSans,
          fontWeight: 700,
          fontSize: compact ? 40 : 56,
          letterSpacing: "-0.025em",
          lineHeight: 1.08,
          color: "#fff",
          textShadow: "0 2px 18px rgba(0,0,0,0.72)",
        }}
      >
        {text}
      </div>
    </>
  );
};

const Ring: React.FC<{box: {x: number; y: number; width: number; height: number}}> = ({box}) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [8, 20], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp"});
  return (
    <div
      style={{
        position: "absolute",
        left: box.x - 10,
        top: box.y - 10,
        width: box.width + 20,
        height: box.height + 20,
        borderRadius: 14,
        border: "3px solid #fff",
        boxShadow: "0 0 0 8px rgba(255,255,255,0.22)",
        opacity,
        pointerEvents: "none",
        zIndex: 4,
      }}
    />
  );
};

const Card: React.FC<{kind: "hook" | "outro"}> = ({kind}) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, 14], [0, 1], {extrapolateRight: "clamp"});
  const y = interpolate(frame, [0, 14], [18, 0], {extrapolateRight: "clamp"});
  return (
    <AbsoluteFill style={{background: colors.obsidian, alignItems: "center", justifyContent: "center"}}>
      <div style={{opacity, transform: `translateY(${y}px)`, textAlign: "center", padding: "0 80px"}}>
        {kind === "hook" ? (
          <>
            <Img
              src={staticFile("images/rune-logo-r-polished.png")}
              style={{width: 96, height: 96, margin: "0 auto 28px", display: "block"}}
            />
            <div style={{fontFamily: fontSans, fontWeight: 700, fontSize: 92, color: "#fff", letterSpacing: "-0.04em"}}>
              Rune
            </div>
            <div style={{marginTop: 18, fontFamily: fontSans, fontWeight: 600, fontSize: 36, color: "#fff"}}>
              The AI next to Power BI Desktop.
            </div>
          </>
        ) : (
          <div
            style={{
              fontFamily: fontSans,
              fontWeight: 700,
              fontSize: 40,
              color: "#fff",
              letterSpacing: "-0.02em",
              lineHeight: 1.25,
            }}
          >
            github.com/christian-hartsough/pbi-companion-app
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};

const Film: React.FC<{clips: Clip[]; callouts: boolean; compact?: boolean}> = ({clips, callouts, compact}) => {
  let cursor = 0;
  return (
    <>
      {clips.map((clip) => {
        const from = cursor;
        cursor += clip.duration;
        return (
          <Sequence key={clip.id + from} from={from} durationInFrames={clip.duration} name={clip.id}>
            <AbsoluteFill style={{background: colors.obsidian}}>
              {clip.card ? (
                <Card kind={clip.card} />
              ) : (
                <OffthreadVideo
                  src={staticFile("footage/take.mp4")}
                  startFrom={clip.from ?? 0}
                  volume={0}
                />
              )}
              {callouts && clip.callout ? <Callout text={clip.callout} compact={compact} /> : null}
              {clip.ring ? <Ring box={clip.ring} /> : null}
            </AbsoluteFill>
          </Sequence>
        );
      })}
    </>
  );
};

export type ProductV5Props = {
  audio?: boolean;
  callouts?: boolean;
  cut?: "main" | "short";
  /** Which soundtrack to bake. Keep v5 and v6 mixes distinct for re-renders. */
  mix?: "v5" | "v6";
};

export const ProductV5: React.FC<ProductV5Props> = ({
  audio = true,
  callouts = true,
  cut = "main",
  mix = "v6",
}) => {
  const clips = cut === "short" ? SHORT : MAIN;
  const file =
    cut === "short"
      ? mix === "v5"
        ? "audio/soundtrack-v5-short.wav"
        : "audio/soundtrack-v6-short.wav"
      : mix === "v5"
        ? "audio/soundtrack-v5.wav"
        : "audio/soundtrack-v6.wav";
  return (
    <AbsoluteFill style={{background: colors.obsidian}}>
      {audio ? <ConditionalAudio enabled file={file} /> : null}
      <Film clips={clips} callouts={callouts} />
    </AbsoluteFill>
  );
};

const calloutAt = (clips: Clip[], frame: number): string => {
  let cursor = 0;
  for (const clip of clips) {
    if (frame < cursor + clip.duration) return clip.card ? "" : clip.callout || "";
    cursor += clip.duration;
  }
  return "";
};

/**
 * Square crop of the 16:9 film. Callouts are drawn on the square so the side crop does not eat them.
 * Model pans to the diagram (three tables do not fit a centered 1080 window).
 * Code pans so the formula and the undo control stay in frame.
 */
const squareView = (frame: number): {originX: number; scale: number} => {
  let cursor = 0;
  for (const clip of MAIN) {
    const end = cursor + clip.duration;
    if (frame < end) {
      if (clip.id === "model") return {originX: 790, scale: 1080 / 1130};
      if (clip.id === "code") return {originX: 490, scale: 1};
      break;
    }
    cursor = end;
  }
  return {originX: (1920 - 1080) / 2, scale: 1};
};

export const ProductV5Square: React.FC<Omit<ProductV5Props, "cut">> = ({
  audio = true,
  callouts = true,
  mix = "v6",
}) => {
  const frame = useCurrentFrame();
  const view = squareView(frame);
  return (
    <AbsoluteFill style={{background: colors.obsidian, overflow: "hidden"}}>
      <div
        style={{
          width: 1920,
          height: 1080,
          position: "absolute",
          left: -view.originX * view.scale,
          top: (1080 - 1080 * view.scale) / 2,
          transform: `scale(${view.scale})`,
          transformOrigin: "top left",
        }}
      >
        <ProductV5 audio={audio} callouts={false} cut="main" mix={mix} />
      </div>
      {callouts ? <Callout text={calloutAt(MAIN, frame)} compact /> : null}
    </AbsoluteFill>
  );
};

export const v5Seconds = {main: V5_MAIN_FRAMES / 30, short: V5_SHORT_FRAMES / 30, sec};
