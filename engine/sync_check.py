"""Voice-to-picture sync check: cross-correlates each beat WAV's loudness envelope against the rendered
video's audio around the beat's timeline slot. Every beat should be within ~0.02-0.05 s.

Usage: python -I sync_check.py <project> [video.mp4]
"""
import json, subprocess, sys
import numpy as np
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # -I mode ignores the script folder
from common import Project, FFMPEG

SR = 8000
HOP = 40  # 5 ms envelope resolution


def pcm(path):
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def env(x):
    n = len(x) // HOP
    e = np.sqrt((x[:n * HOP].reshape(n, HOP) ** 2).mean(1) + 1e-9)
    e = np.log(e)
    return (e - e.mean()) / (e.std() + 1e-9)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    p = Project(sys.argv[1])
    story = json.loads((p.build / "story.json").read_text(encoding="utf-8"))
    vid = sys.argv[2] if len(sys.argv) > 2 else None
    if not vid:
        c = sorted(p.out.glob("*-final.mp4"), key=lambda f: f.stat().st_mtime) or sorted(p.out.glob("*.mp4"), key=lambda f: f.stat().st_mtime)
        if not c:
            sys.exit("!! no rendered video in out/")
        vid = c[-1]
    print(f"checking {vid}")
    full = env(pcm(vid))
    fps = story["fps"]
    bad = 0
    for l in story["lines"]:
        if not l.get("file"):
            continue
        e = env(pcm(p.assets / l["file"]))
        at = (l["from"] / fps + l["voiceAt"]) * SR / HOP
        win = int(0.5 * SR / HOP)
        a = int(at) - win
        seg = full[max(0, a): int(at) + len(e) + win]
        if len(seg) < len(e):
            print(f"!! {l['id']}: outside the video")
            bad += 1
            continue
        corr = np.correlate(seg, e, "valid")
        off = (np.argmax(corr) + max(0, a) - at) * HOP / SR
        flag = "!!" if abs(off) > 0.05 else "  "
        bad += flag == "!!"
        print(f"{flag} {l['id']:10} offset {off:+.3f}s")
    print("ALL IN SYNC" if not bad else f"!! {bad} beats out of sync")


if __name__ == "__main__":
    main()
