import React from "react";
import {interpolate, useCurrentFrame} from "remotion";
import {easing} from "../theme";

const bezier =
  (x1: number, y1: number, x2: number, y2: number) =>
  (t: number): number => {
    // cubic bezier y-for-x approximation via Newton; fine for motion
    let x = t;
    for (let i = 0; i < 5; i++) {
      const cx = 3 * x1;
      const bx = 3 * (x2 - x1) - cx;
      const ax = 1 - cx - bx;
      const slope = 3 * ax * x * x + 2 * bx * x + cx;
      if (Math.abs(slope) < 1e-6) break;
      const xRes = ((ax * x + bx) * x + cx) * x - t;
      x -= xRes / slope;
    }
    const cy = 3 * y1;
    const by = 3 * (y2 - y1) - cy;
    const ay = 1 - cy - by;
    return ((ay * x + by) * x + cy) * x;
  };

const easeOut = bezier(...easing.out);

export const FadeUp: React.FC<{
  delay?: number;
  children: React.ReactNode;
  style?: React.CSSProperties;
}> = ({delay = 0, children, style}) => {
  const frame = useCurrentFrame();
  const t = interpolate(frame, [delay, delay + 12], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: easeOut,
  });
  return (
    <div style={{opacity: t, transform: `translateY(${(1 - t) * 18}px)`, ...style}}>
      {children}
    </div>
  );
};
