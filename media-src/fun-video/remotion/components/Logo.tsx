import React from "react";
import {Img, staticFile} from "remotion";

export const Logo: React.FC<{size?: number}> = ({size = 32}) => {
  return (
    <Img
      src={staticFile("images/rune-logo-r-polished.png")}
      style={{width: size, height: size, objectFit: "contain", display: "block"}}
    />
  );
};
