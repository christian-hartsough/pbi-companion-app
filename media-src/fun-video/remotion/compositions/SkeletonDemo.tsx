import React from "react";
import {AbsoluteFill, Sequence} from "remotion";
import {CaptionBar} from "../components/CaptionBar";
import {BEATS, TOTAL_FRAMES} from "../beats";
import {colors, fontMono, fontSans, FPS, sec} from "../theme";
import {FadeUp} from "../components/FadeUp";
import {PaperGrain} from "../components/PaperGrain";

export {TOTAL_FRAMES};

export const SkeletonDemo: React.FC<{captions?: boolean}> = ({captions = true}) => {
  return (
    <AbsoluteFill style={{background: colors.obsidian, fontFamily: fontSans, color: colors.ink}}>
      {BEATS.map((beat, i) => (
        <Sequence
          key={beat.id}
          from={sec(beat.startSec)}
          durationInFrames={Math.max(1, sec(beat.durationSec))}
          name={beat.id}
        >
          <AbsoluteFill
            style={{
              background:
                "radial-gradient(80% 70% at 20% 0%, rgba(51,230,255,0.12), transparent 55%), #0b121a",
              padding: 80,
            }}
          >
            <PaperGrain />
            <FadeUp>
              <div style={{color: colors.accentStrong, fontFamily: fontMono, fontSize: 14, letterSpacing: "0.14em"}}>
                BEAT {i + 1} / {BEATS.length} · {beat.startSec.toFixed(1)}s–{(beat.startSec + beat.durationSec).toFixed(1)}s
              </div>
              <h1 style={{fontSize: 56, letterSpacing: "-0.04em", margin: "16px 0 12px"}}>{beat.id}</h1>
              <p style={{fontSize: 24, color: colors.inkMuted, maxWidth: 900, lineHeight: 1.4}}>{beat.purpose}</p>
              <p style={{fontFamily: fontMono, color: colors.accentStrong, marginTop: 24}}>{beat.caption}</p>
              <p style={{color: colors.inkMuted, marginTop: 8, fontSize: 14}}>
                {beat.kind}
                {beat.activeItem ? ` · band: ${beat.activeItem}` : ""} · {beat.durationSec}s
              </p>
            </FadeUp>
            {captions && <CaptionBar text={beat.caption} />}
          </AbsoluteFill>
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};

export const skeletonMeta = {fps: FPS, durationInFrames: TOTAL_FRAMES};
