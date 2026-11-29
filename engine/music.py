"""Original background score + sound effects, synthesised with numpy only (no samples, no licences).

Moods: doc (cinematic D minor, 72 bpm) · folk (warm major, 66 bpm, no drum) · comedy (bouncy major, 112 bpm)
       · tense (dark minor drone, 60 bpm)
Writes assets/audio/music.wav and (if missing) whoosh.wav, impact.wav, tick.wav, riser.wav.

Usage: python -I music.py <project> [seconds|auto] [mood]
"""
import json, sys, wave
import numpy as np
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # -I mode ignores the script folder
from common import Project

MOODS = {
    "doc":    dict(bpm=72,  prog=[[50, 53, 57], [46, 50, 53], [53, 57, 60], [48, 52, 55]], drum=0.34, arp=0.14, pad=0.55, bars=2),
    "folk":   dict(bpm=66,  prog=[[55, 59, 62], [52, 55, 59], [48, 52, 55], [50, 54, 57]], drum=0.0,  arp=0.22, pad=0.45, bars=2),
    "comedy": dict(bpm=112, prog=[[60, 64, 67], [57, 60, 64], [53, 57, 60], [55, 59, 62]], drum=0.28, arp=0.30, pad=0.30, bars=1),
    "tense":  dict(bpm=60,  prog=[[45, 48, 52], [45, 48, 51], [41, 45, 48], [44, 47, 50]], drum=0.40, arp=0.08, pad=0.60, bars=2),
}
SR = 32000


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def saw(freq, t, harmonics=8):
    x = np.zeros_like(t)
    for h in range(1, harmonics + 1):
        x += np.sin(2 * np.pi * freq * h * t) / h
    return x


def lowpass(x, cutoff):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / np.sqrt(1 + (f / cutoff) ** 4)
    return np.fft.irfft(X, len(x))


def write(path, x, stereo_delay=0.011):
    x = x / (np.max(np.abs(x)) or 1) * 0.85
    dl = int(stereo_delay * SR)
    st = np.stack([x, np.concatenate([np.zeros(dl), x[:-dl]])], axis=1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())


def score(DUR, mood):
    M = MOODS.get(mood, MOODS["doc"])
    rng = np.random.default_rng(11)
    n = int(DUR * SR)
    t_all = np.arange(n) / SR
    BEAT = 60 / M["bpm"]; BAR = 4 * BEAT; CL = M["bars"] * BAR
    pad = np.zeros(n); bass = np.zeros(n); arp = np.zeros(n); drum = np.zeros(n)
    k, start = 0, 0.0
    while start < DUR:
        chord = M["prog"][k % 4]
        a = int(start * SR); b = min(n, a + int((CL + 2.5) * SR))
        t = np.arange(b - a) / SR
        env = np.minimum(1, t / 1.8) * np.clip((CL + 2.5 - t) / 2.5, 0, 1)
        for m in chord:
            for det in (-0.12, 0.0, 0.12):
                pad[a:b] += env * saw(hz(m + det), t + rng.uniform(0, 1)) * 0.18
        root = chord[0] - 24 if chord[0] >= 52 else chord[0] - 12
        bass[a:b] += env * (np.sin(2 * np.pi * hz(root) * t) + 0.3 * np.sin(2 * np.pi * hz(root) * 2 * t))
        tones = chord + [chord[0] + 12, chord[1] + 12]
        order = [0, 2, 1, 3, 2, 4, 3, 1]
        step = BEAT / 2
        decay = 9.0 if mood == "comedy" else 3.2
        for j in range(int(CL / step)):
            s = int((start + j * step) * SR)
            if s >= n:
                break
            e = min(n, s + int(1.6 * SR))
            tt = np.arange(e - s) / SR
            f0 = hz(tones[order[j % 8]] + 12)
            note = sum(np.sin(2 * np.pi * f0 * h * tt) * (0.5 ** (h - 1)) for h in (1, 2, 3))
            arp[s:e] += note * np.exp(-tt * decay) * np.minimum(1, tt / 0.004) * (0.55 + 0.45 * ((j % 4) == 0))
        if M["drum"]:
            beats_per = M["bars"] * (4 if mood == "comedy" else 1)
            for bb in range(beats_per):
                s = int((start + bb * (BEAT if mood == "comedy" else BAR)) * SR)
                if s >= n:
                    break
                e = min(n, s + int(1.2 * SR))
                tt = np.arange(e - s) / SR
                drum[s:e] += np.sin(2 * np.pi * (48 + 40 * np.exp(-tt * 18)) * tt) * np.exp(-tt * (9 if mood == "comedy" else 4.5))
        start += CL
        k += 1
    pad = lowpass(pad, 1800); arp = lowpass(arp, 3500)
    d = int(BEAT * 0.75 * SR)
    echo = np.zeros(n)
    if n > 2 * d:
        echo[d:] = arp[:-d] * 0.35; echo[2 * d:] += arp[:-2 * d] * 0.15
    swell = 0.75 + 0.25 * np.sin(2 * np.pi * t_all / 41)
    intro = np.clip((t_all - 6) / 6, 0, 1)
    nz = lambda x: x / (np.max(np.abs(x)) or 1)
    mix = nz(pad) * M["pad"] * swell + nz(bass) * 0.35 + nz(arp + echo) * M["arp"] * intro + nz(drum) * M["drum"] * intro
    fade = min(int(4 * SR), n // 4)
    mix[:fade] *= np.linspace(0, 1, fade); mix[-fade:] *= np.linspace(1, 0, fade)
    return mix


def sfx(p):
    rng = np.random.default_rng(3)
    t = np.arange(int(0.7 * SR)) / SR
    nn = np.convolve(rng.standard_normal(len(t)), np.ones(30) / 30, "same")
    write(p.audio / "whoosh.wav", nn * np.sin(np.pi * t / t[-1]) ** 2, 0.005)
    t = np.arange(int(2.6 * SR)) / SR
    boom = np.sin(2 * np.pi * (38 + 90 * np.exp(-t * 9)) * t) * np.exp(-t * 1.6)
    noise = np.convolve(rng.standard_normal(len(t)), np.ones(40) / 40, "same") * np.exp(-t * 7) * 0.8
    write(p.audio / "impact.wav", boom + noise, 0.005)
    t = np.arange(int(0.06 * SR)) / SR
    write(p.audio / "tick.wav", np.sin(2 * np.pi * 2400 * t) * np.exp(-t * 90) + 0.3 * rng.standard_normal(len(t)) * np.exp(-t * 200), 0.002)
    t = np.arange(int(2.2 * SR)) / SR
    nn = np.convolve(rng.standard_normal(len(t)), np.ones(12) / 12, "same")
    env = (t / t[-1]) ** 2 * np.clip((t[-1] - t) / 0.15, 0, 1)
    write(p.audio / "riser.wav", (nn * 0.6 + np.sin(2 * np.pi * (200 + 500 * (t / t[-1]) ** 2) * t) * 0.4) * env, 0.005)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    p = Project(sys.argv[1])
    arg = sys.argv[2] if len(sys.argv) > 2 else "auto"
    mood = sys.argv[3] if len(sys.argv) > 3 else (p.data.get("music_mood") or "doc")
    if arg == "auto":
        sj = p.build / "story.json"
        if sj.exists():
            s = json.loads(sj.read_text(encoding="utf-8"))
            DUR = s["total"] / s["fps"] + 4
        else:
            DUR = float(p.cfg.get("target_seconds") or 120) + 4
    else:
        DUR = float(arg)
    write(p.audio / "music.wav", score(DUR, mood))
    sfx(p)
    print(f"music.wav {DUR:.0f}s mood={mood}; sfx whoosh/impact/tick/riser written to assets/audio/")


if __name__ == "__main__":
    main()
