import React from "react";
import { Composition, registerRoot } from "remotion";
import { Motion } from "./Motion.jsx";
import data from "../data.json";

registerRoot(() => (
  <Composition id="Motion" component={Motion} width={1080} height={1920} fps={30} durationInFrames={90} defaultProps={data}
    calculateMetadata={({ props }) => ({ fps: props.fps || 30, durationInFrames: Math.max(1, Math.round(props.duration * (props.fps || 30))) })} />
));
