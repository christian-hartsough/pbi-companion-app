import React from "react";
import {Composition, Folder} from "remotion";
import {TOTAL_FRAMES} from "./beats";
import {SkeletonDemo} from "./compositions/SkeletonDemo";
import {demoFrames, ProductDemo, ProductSquare} from "./compositions/ProductDemo";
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
