import React from "react";
import {Composition, Folder} from "remotion";
import {TOTAL_FRAMES} from "./beats";
import {SkeletonDemo} from "./compositions/SkeletonDemo";
import {demoFrames, ProductDemo, ProductSquare} from "./compositions/ProductDemo";
import {ProductV5, ProductV5Square, V5_MAIN_FRAMES, V5_SHORT_FRAMES} from "./compositions/ProductV5";
import {FPS, HEIGHT, WIDTH} from "./theme";

export const RemotionRoot: React.FC = () => {
  return (
    <Folder name="RuneFun">
      <Composition
        id="SkeletonDemo"
        component={SkeletonDemo}
        durationInFrames={TOTAL_FRAMES}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
      />
      <Composition
        id="ProductDemoSilent"
        component={ProductDemo}
        durationInFrames={demoFrames.main}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
        defaultProps={{captions: false, audio: false, cut: "main"}}
      />
      <Composition
        id="ProductDemoCaptions"
        component={ProductDemo}
        durationInFrames={demoFrames.main}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
        defaultProps={{captions: true, audio: false, cut: "main"}}
      />
      <Composition
        id="ProductDemo"
        component={ProductDemo}
        durationInFrames={demoFrames.main}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
        defaultProps={{captions: true, audio: true, cut: "main"}}
      />
      <Composition
        id="ProductDemoShort"
        component={ProductDemo}
        durationInFrames={demoFrames.short}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
        defaultProps={{captions: true, audio: true, cut: "short"}}
      />
      <Composition
        id="ProductV5"
        component={ProductV5}
        durationInFrames={V5_MAIN_FRAMES}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
        defaultProps={{audio: true, callouts: true, cut: "main", mix: "v6"}}
      />
      <Composition
        id="ProductV5Short"
        component={ProductV5}
        durationInFrames={V5_SHORT_FRAMES}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
        defaultProps={{audio: true, callouts: true, cut: "short", mix: "v6"}}
      />
      <Composition
        id="ProductV5Square"
        component={ProductV5Square}
        durationInFrames={V5_MAIN_FRAMES}
        fps={FPS}
        width={HEIGHT}
        height={HEIGHT}
        defaultProps={{audio: true, callouts: true, mix: "v6"}}
      />
      <Composition
        id="ProductDemoSquare"
        component={ProductSquare}
        durationInFrames={demoFrames.main}
        fps={FPS}
        width={HEIGHT}
        height={HEIGHT}
        defaultProps={{captions: true, audio: true, cut: "main"}}
      />
    </Folder>
  );
};
