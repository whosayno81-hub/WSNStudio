export type Caption = { text: string; start: number; end: number };
export type Shot = { name: string; offset: number; frames: number; prompt: string; asset: string | null; clipLen: number | null };
export type Line = {
  id: string; section: string; sectionTitle: string; text: string; file: string | null; speech: number; voiceAt: number;
  from: number; frames: number; dur: number; at: number; bg: string; overlay: string; overlayText: string; overlaySub: string;
  prompts: string[]; shots: Shot[]; captions: Caption[];
};
export type Story = {
  fps: number; width: number; height: number; total: number; title: string; watermark: string; accent: string;
  musicVolume: number; music: boolean; sfx: boolean; captionSize: number;
  thumbnail: { line1: string; line2: string; badge: string; color: string };
  lines: Line[];
};
