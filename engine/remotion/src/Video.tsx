import React, { createContext, useContext } from "react";
import { AbsoluteFill, Audio, Img, OffthreadVideo, Sequence, continueRender, delayRender, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Line, Shot, Story } from "./types";

const hindiFamily = "Noto Sans Devanagari UI";
if (typeof FontFace !== "undefined") {
  const fontWait = delayRender("Loading bundled Devanagari font");
  const font = new FontFace(hindiFamily, `url("${staticFile("fonts/NotoSansDevanagariUI-Regular.ttf")}") format("truetype")`);
  font.load()
    .then((loaded) => { document.fonts.add(loaded); continueRender(fontWait); })
    .catch((err) => { console.error("Bundled Devanagari font failed to load", err); continueRender(fontWait); });
}
const hindi = `"${hindiFamily}", "Nirmala UI", sans-serif`;
const latin = `"Segoe UI", Arial, sans-serif`;
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const XF = 12; // crossfade frames between beats
const TEXT = "#f6f2e8", DIM = "#c4c8cf";

/** u = design unit: 1 at 1920 px wide (16:9); vertical videos get bigger text relative to width */
const Ctx = createContext({ u: 1, vertical: false, accent: "#f2c14e" });
const useU = () => useContext(Ctx);
const fontFor = (t: string) => (/[ऀ-ॿ]/.test(t) ? hindi : latin);

const useIn = (delay = 0, damping = 14) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  return spring({ frame: f - delay, fps, config: { damping, mass: 0.7 } });
};
const useOut = (n: number) => interpolate(useCurrentFrame(), [n - 10, n], [1, 0], clamp);

/* ───────────── backgrounds ───────────── */
const ShotView: React.FC<{ s: Shot; i: number }> = ({ s, i }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { u } = useU();
  const t = f / Math.max(1, s.frames);
  if (s.asset?.endsWith(".mp4")) {
    const rate = s.clipLen ? Math.max(0.6, Math.min(1, s.clipLen / ((s.frames + XF) / fps))) : 1;
    return <OffthreadVideo src={staticFile(s.asset)} muted playbackRate={rate} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${1.02 + t * 0.04})` }} />;
  }
  if (s.asset) {
    const dir = i % 4;
    const sc = dir < 2 ? 1.05 + t * 0.12 : 1.17 - t * 0.12;
    const x = (dir % 2 ? -1 : 1) * (t - 0.5) * 50 * u;
    return <Img src={staticFile(s.asset)} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${sc}) translateX(${x}px)` }} />;
  }
  return (
    <AbsoluteFill style={{ background: `linear-gradient(${135 + i * 40}deg, #101a28, #1d2b1f 60%, #2a1c10)`, padding: 60 * u }}>
      <AbsoluteFill style={{ background: `radial-gradient(circle at ${30 + t * 40}% 40%, #ffffff14, transparent 50%)` }} />
      <div style={{ fontFamily: latin, fontSize: 22 * u, color: "#ffffff66", marginTop: 90 * u }}>MISSING SHOT {s.name}: {s.prompt.slice(0, 100)}</div>
    </AbsoluteFill>
  );
};

const Fade: React.FC<{ first: boolean; children: React.ReactNode }> = ({ first, children }) => {
  const f = useCurrentFrame();
  return <AbsoluteFill style={{ opacity: first ? 1 : interpolate(f, [0, XF], [0, 1], clamp) }}>{children}</AbsoluteFill>;
};

const TitleCardBg: React.FC = () => {
  const { accent } = useU();
  const f = useCurrentFrame();
  return <AbsoluteFill style={{ background: `radial-gradient(circle at ${40 + Math.sin(f / 40) * 10}% 40%, ${accent}33, #05080d 60%)` }} />;
};

const Background: React.FC<{ l: Line; idx: number }> = ({ l, idx }) => {
  const f = useCurrentFrame();
  const a = idx === 0 ? 1 : interpolate(f, [0, XF], [0, 1], clamp);
  return (
    <AbsoluteFill style={{ opacity: a }}>
      {l.shots.length === 0 ? <TitleCardBg /> : l.shots.map((s, i) => (
        <Sequence key={s.name} from={i === 0 ? 0 : (idx === 0 ? 0 : XF) + s.offset - XF} durationInFrames={s.frames + XF * 3}>
          <Fade first={i === 0}><ShotView s={s} i={idx + i} /></Fade>
        </Sequence>
      ))}
      <AbsoluteFill style={{ background: "linear-gradient(180deg, #0008 0%, transparent 22%, transparent 62%, #000b 100%)" }} />
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at center, transparent 55%, #000a 100%)" }} />
      <AbsoluteFill style={{ opacity: 0.05, backgroundImage: "repeating-radial-gradient(circle at 17% 32%, #fff 0 1px, transparent 1px 3px)", backgroundPosition: `${(f * 37) % 50}px ${(f * 53) % 50}px` }} />
    </AbsoluteFill>
  );
};

/* ───────────── overlays ───────────── */
const Hook: React.FC<{ l: Line; n: number }> = ({ l, n }) => {
  const { u, accent } = useU();
  const { fps } = useVideoConfig();
  const a = useIn(l.voiceAt * fps, 11), b = useIn(l.voiceAt * fps + 18);
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", opacity: useOut(n), paddingBottom: 140 * u, textAlign: "center" }}>
      <div style={{ fontFamily: fontFor(l.overlayText), fontWeight: 800, fontSize: 140 * u, lineHeight: 1.15, color: accent, textShadow: "0 10px 50px #000", transform: `scale(${interpolate(a, [0, 1], [1.5, 1])})`, opacity: a, padding: `0 ${60 * u}px` }}>{l.overlayText}</div>
      {l.overlaySub && <div style={{ fontFamily: fontFor(l.overlaySub), fontWeight: 700, fontSize: 66 * u, color: TEXT, textShadow: "0 6px 30px #000", opacity: b, transform: `translateY(${(1 - b) * 40}px)` }}>{l.overlaySub}</div>}
    </AbsoluteFill>
  );
};

const Title: React.FC<{ l: Line; n: number }> = ({ l, n }) => {
  const { u, accent } = useU();
  const f = useCurrentFrame();
  const a = useIn(6, 18), b = useIn(26);
  const sweep = interpolate(f, [20, 70], [-30, 130], clamp);
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", opacity: useOut(n), paddingBottom: 120 * u, background: "radial-gradient(ellipse at center, #0009 0%, transparent 60%)", textAlign: "center" }}>
      <div style={{ fontFamily: fontFor(l.overlayText), fontWeight: 800, fontSize: 160 * u, lineHeight: 1.1, opacity: a, transform: `scale(${interpolate(a, [0, 1], [0.85, 1])})`, padding: `0 ${60 * u}px`,
        backgroundImage: `linear-gradient(100deg, ${accent} ${sweep - 20}%, #fff6d6 ${sweep}%, ${accent} ${sweep + 20}%)`, WebkitBackgroundClip: "text", color: "transparent", filter: "drop-shadow(0 8px 30px #000)" }}>
        {l.overlayText}
      </div>
      <div style={{ width: interpolate(b, [0, 1], [0, 760 * u]), height: 4 * u, background: accent, margin: `${6 * u}px 0 ${16 * u}px` }} />
      {l.overlaySub && <div style={{ fontFamily: fontFor(l.overlaySub), fontWeight: 700, fontSize: 76 * u, color: TEXT, opacity: b, textShadow: "0 6px 30px #000" }}>{l.overlaySub}</div>}
    </AbsoluteFill>
  );
};

const Lower: React.FC<{ l: Line; n: number }> = ({ l, n }) => {
  const { u, accent, vertical } = useU();
  const a = useIn(8), b = useIn(18);
  return (
    <AbsoluteFill style={{ opacity: useOut(n) }}>
      <div style={{ position: "absolute", left: 80 * u, right: 80 * u, bottom: (vertical ? 520 : 220) * u, transform: `translateX(${(1 - a) * -120 * u}px)`, opacity: a }}>
        <div style={{ display: "flex", alignItems: "stretch", gap: 20 * u }}>
          <div style={{ width: 8 * u, background: accent, borderRadius: 4 * u }} />
          <div>
            <div style={{ fontFamily: fontFor(l.overlayText), fontWeight: 800, fontSize: 72 * u, color: TEXT, lineHeight: 1.15, textShadow: "0 4px 24px #000" }}>{l.overlayText}</div>
            {l.overlaySub && <div style={{ fontFamily: fontFor(l.overlaySub), fontWeight: 600, fontSize: 40 * u, color: DIM, opacity: b, textShadow: "0 3px 16px #000" }}>{l.overlaySub}</div>}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

const Quote: React.FC<{ l: Line; n: number }> = ({ l, n }) => {
  const { u, accent } = useU();
  const a = useIn(6);
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", opacity: useOut(n), paddingBottom: 160 * u }}>
      <div style={{ maxWidth: 1400 * u, padding: `${30 * u}px ${50 * u}px`, borderRadius: 24 * u, background: "#000b", borderLeft: `${10 * u}px solid ${accent}`, opacity: a, transform: `scale(${interpolate(a, [0, 1], [0.9, 1])})` }}>
        <div style={{ fontFamily: fontFor(l.overlayText), fontWeight: 700, fontSize: 64 * u, color: TEXT, lineHeight: 1.3 }}>“{l.overlayText}”</div>
        {l.overlaySub && <div style={{ fontFamily: fontFor(l.overlaySub), fontWeight: 600, fontSize: 36 * u, color: accent, marginTop: 14 * u }}>— {l.overlaySub}</div>}
      </div>
    </AbsoluteFill>
  );
};

const Outro: React.FC<{ l: Line; n: number }> = ({ l, n }) => {
  const { u, accent } = useU();
  const a = useIn(10), b = useIn(30);
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", opacity: useOut(n), background: "#0007", textAlign: "center", paddingBottom: 120 * u }}>
      <div style={{ fontFamily: fontFor(l.overlayText || "x"), fontWeight: 800, fontSize: 110 * u, color: accent, opacity: a, textShadow: "0 8px 30px #000" }}>{l.overlayText || "धन्यवाद!"}</div>
      <div style={{ marginTop: 30 * u, padding: `${10 * u}px ${44 * u}px ${16 * u}px`, borderRadius: 999, background: "#e53935", fontFamily: hindi, fontWeight: 800, fontSize: 60 * u, color: "#fff", opacity: b, transform: `scale(${interpolate(b, [0, 1], [0.7, 1])})` }}>
        {l.overlaySub || "SUBSCRIBE 🔔"}
      </div>
    </AbsoluteFill>
  );
};

const Overlay: React.FC<{ l: Line }> = ({ l }) => {
  const n = l.frames;
  const kind = (l.overlay || "").toLowerCase();
  if (!l.overlayText && kind !== "outro") return null;
  switch (kind) {
    case "hook": return <Hook l={l} n={n} />;
    case "title": return <Title l={l} n={n} />;
    case "quote": return <Quote l={l} n={n} />;
    case "outro": return <Outro l={l} n={n} />;
    default: return <Lower l={l} n={n} />;
  }
};

/* ───────────── chrome ───────────── */
const Chapter: React.FC<{ l: Line; fresh: boolean }> = ({ l, fresh }) => {
  const { u, accent } = useU();
  const f = useCurrentFrame();
  const a = useIn(10);
  if (!fresh || !l.sectionTitle) return null;
  const out = interpolate(f, [130, 150], [1, 0], clamp);
  return (
    <div style={{ position: "absolute", top: 40 * u, left: 56 * u, display: "flex", alignItems: "center", gap: 14 * u, padding: `${4 * u}px ${26 * u}px ${8 * u}px`, borderRadius: 999, background: "#000a",
      border: `${2 * u}px solid ${accent}`, opacity: a * out, transform: `translateX(${(1 - a) * -40}px)` }}>
      <div style={{ width: 12 * u, height: 12 * u, borderRadius: 9 * u, background: accent }} />
      <span style={{ fontFamily: fontFor(l.sectionTitle), fontWeight: 700, fontSize: 32 * u, color: TEXT }}>{l.sectionTitle}</span>
    </div>
  );
};

const Captions: React.FC<{ l: Line; size: number }> = ({ l, size }) => {
  const { u, vertical } = useU();
  const { fps } = useVideoConfig();
  const t = useCurrentFrame() / fps;
  const cap = l.captions.find((c) => t >= c.start - 0.05 && t < c.end + 0.1);
  if (!cap) return null;
  const k = interpolate(t, [cap.start - 0.05, cap.start + 0.12], [0, 1], clamp);
  return (
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: (vertical ? 420 : 60) * u }}>
      <div style={{ maxWidth: (vertical ? 980 : 1600) * u, padding: `${4 * u}px ${34 * u}px ${12 * u}px`, borderRadius: 14 * u, background: "#000000b8", fontFamily: fontFor(cap.text), fontWeight: 700,
        fontSize: size || 50 * u, color: TEXT, textAlign: "center", opacity: k, transform: `translateY(${(1 - k) * 10}px)` }}>{cap.text}</div>
    </AbsoluteFill>
  );
};

const Sfx: React.FC<{ l: Line; idx: number }> = ({ l, idx }) => {
  const kind = (l.overlay || "").toLowerCase();
  return (
    <>
      {idx > 0 && <Audio src={staticFile("audio/whoosh.wav")} volume={0.18} />}
      {(kind === "hook" || kind === "title") && l.overlayText && <Sequence from={4}><Audio src={staticFile("audio/impact.wav")} volume={0.4} /></Sequence>}
    </>
  );
};

export const Main: React.FC<Story> = (story) => {
  const { width, height, total, lines } = story;
  const vertical = height > width;
  const u = vertical ? width / 1080 * 0.95 : width / 1920;
  return (
    <Ctx.Provider value={{ u, vertical, accent: story.accent || "#f2c14e" }}>
      <AbsoluteFill style={{ background: "#05080d" }}>
        {lines.map((l, i) => (
          <Sequence key={l.id + "bg"} from={Math.max(0, l.from - (i ? XF : 0))} durationInFrames={l.frames + (i ? XF : 0)} name={`${l.id} bg`}>
            <Background l={l} idx={i} />
          </Sequence>
        ))}
        {lines.map((l, i) => (
          <Sequence key={l.id} from={l.from} durationInFrames={l.frames} name={l.id}>
            <Overlay l={l} />
            <Chapter l={l} fresh={lines[i - 1]?.section !== l.section} />
            <Captions l={l} size={story.captionSize} />
            {l.file && <Sequence from={Math.round(l.voiceAt * story.fps)}><Audio src={staticFile(l.file)} /></Sequence>}
            {story.sfx && <Sfx l={l} idx={i} />}
          </Sequence>
        ))}
        {story.watermark && (
          <div style={{ position: "absolute", right: 50 * u, bottom: (vertical ? 120 : 30) * u, fontFamily: latin, fontWeight: 800, fontSize: 22 * u, letterSpacing: 3 * u, color: "#ffffff55" }}>{story.watermark}</div>
        )}
        {story.music && (
          <Audio src={staticFile("audio/music.wav")}
            volume={(fr) => total > 200
              ? interpolate(fr, [0, 20, 30, 60, total - 120, total - 75, total], [0, 0.3, 0.3, story.musicVolume, story.musicVolume, 0.28, 0], clamp)
              : interpolate(fr, [0, 15, total - 15, total], [0, story.musicVolume, story.musicVolume, 0], clamp)} />
        )}
      </AbsoluteFill>
    </Ctx.Provider>
  );
};
