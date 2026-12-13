import React from "react";
import {AbsoluteFill, Sequence} from "remotion";
import {BEATS, shortBeats, SHORT_TOTAL_FRAMES, TOTAL_FRAMES, type Beat} from "../beats";
import {CaptionBar} from "../components/CaptionBar";
import {ConditionalAudio} from "../components/ConditionalAudio";
import {Hook} from "../scenes/ProductDemo/Hook";
import {Problem} from "../scenes/ProductDemo/Problem";
import {Solution} from "../scenes/ProductDemo/Solution";
import {Overview} from "../scenes/ProductDemo/Overview";
import {CoreAsk} from "../scenes/ProductDemo/CoreAsk";
import {CoreCode} from "../scenes/ProductDemo/CoreCode";
import {Payoff} from "../scenes/ProductDemo/Payoff";
import {Differentiator} from "../scenes/ProductDemo/Differentiator";
import {Benefits} from "../scenes/ProductDemo/Benefits";
import {Setup} from "../scenes/ProductDemo/Setup";
import {Outro} from "../scenes/ProductDemo/Outro";
import {colors, sec} from "../theme";

const SCENE: Record<string, React.FC> = {
  hook: Hook,
  problem: Problem,
  solution: Solution,
  overview: Overview,
  coreAsk: CoreAsk,
  coreCode: CoreCode,
  payoff: Payoff,
  diff: Differentiator,
  benefits: Benefits,
  setup: Setup,
  outro: Outro,
};

export type DemoProps = {
  captions?: boolean;
  audio?: boolean;
  cut?: "main" | "short";
  square?: boolean;
};

const Timeline: React.FC<{beats: Beat[]; captions: boolean}> = ({beats, captions}) => (
  <>
    {beats.map((beat) => {
      const Comp = SCENE[beat.id];
      return (
        <Sequence
          key={`${beat.id}-${beat.startSec}`}
          from={sec(beat.startSec)}
          durationInFrames={Math.max(1, sec(beat.durationSec))}
          name={beat.id}
        >
          <AbsoluteFill>
            <Comp />
            {captions && <CaptionBar text={beat.caption} compact={false} />}
          </AbsoluteFill>
        </Sequence>
      );
    })}
  </>
);

export const ProductDemo: React.FC<DemoProps> = ({
  captions = true,
  audio = true,
  cut = "main",
  square = false,
}) => {
  const beats = cut === "short" ? shortBeats() : BEATS;
  const audioFile = cut === "short" ? "audio/soundtrack-short.wav" : "audio/soundtrack.wav";
  return (
    <AbsoluteFill style={{background: colors.obsidian, overflow: "hidden"}}>
      {audio && <ConditionalAudio enabled file={audioFile} />}
      <Timeline beats={beats} captions={captions} />
      {square ? null : null}
    </AbsoluteFill>
  );
};

export const ProductSquare: React.FC<DemoProps> = (props) => {
  return (
    <AbsoluteFill style={{background: colors.obsidian, overflow: "hidden"}}>
      <div
        style={{
          width: 1920,
          height: 1080,
          position: "absolute",
          left: "50%",
          top: "50%",
          transform: "translate(-50%, -50%) scale(1.12)",
          transformOrigin: "center center",
        }}
      >
        <ProductDemo {...props} />
      </div>
    </AbsoluteFill>
  );
};

export const demoFrames = {main: TOTAL_FRAMES, short: SHORT_TOTAL_FRAMES};
