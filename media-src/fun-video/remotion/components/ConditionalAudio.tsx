import React from "react";
import {Audio, staticFile} from "remotion";

export const ConditionalAudio: React.FC<{enabled?: boolean; file?: string}> = ({
  enabled = true,
  file = "audio/soundtrack.wav",
}) => {
  if (!enabled) return null;
  return <Audio src={staticFile(file)} />;
};
