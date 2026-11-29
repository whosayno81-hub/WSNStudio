import React from "react";
import { Composition } from "remotion";
import { Main } from "./Video";
import { Story } from "./types";

// The story (build/story.json of a project) is passed with --props=<file>; assets come from --public-dir=<project>/assets
const placeholder: Story = {
  fps: 30, width: 1920, height: 1080, total: 150, title: "Who Said Studio", watermark: "", accent: "#f2c14e",
  musicVolume: 0.12, music: false, sfx: false, captionSize: 0,
  thumbnail: { line1: "", line2: "", badge: "", color: "#f2c14e" },
  lines: [{
    id: "s01-01", section: "s01", sectionTitle: "", text: "प्रोजेक्ट खोलें और Prepare Data चलाएँ", file: null, speech: 3, voiceAt: 1,
    from: 0, frames: 150, dur: 5, at: 0, bg: "flow", overlay: "hook", overlayText: "Who Said Studio", overlaySub: "", prompts: [], shots: [],
    captions: [{ text: "प्रोजेक्ट खोलें और Prepare Data चलाएँ", start: 1, end: 4 }],
  }],
};

export const RemotionRoot: React.FC = () => (
  <Composition
    id="Main"
    component={Main}
    defaultProps={placeholder}
    durationInFrames={placeholder.total}
    fps={30}
    width={1920}
    height={1080}
    calculateMetadata={({ props }) => ({ durationInFrames: props.total, fps: props.fps, width: props.width, height: props.height })}
  />
);
