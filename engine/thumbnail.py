"""Thumbnail with big Devanagari text (FFmpeg drawtext with a bundled/configured font that shapes Hindi correctly).

Background: a given image, or a frame grabbed from the rendered video at --time, or the first panel.
Size: 1280x720 for 16:9 projects, 1080x1920 for 9:16.
Text comes from project.json -> thumbnail.line1 / line2 / badge / color.

Usage: python -I thumbnail.py <project> [--image path] [--time 12.5] [--video path]
Output: out/<name>-thumbnail.jpg
"""
import subprocess, sys
from pathlib import Path
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # -I mode ignores the script folder
from common import Project, FFMPEG, DEFAULT_CAPTION_FONT, ff_escape_path


def opt(flag):
    if flag in sys.argv:
        i = sys.argv.index(flag)
        return sys.argv[i + 1]
    return None


def esc_text(t):
    return t.replace("\\", "\\\\").replace("'", "\u2019").replace(":", "\\:").replace("%", "\\%")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    p = Project(sys.argv[1])
    th = p.data.get("thumbnail") or {}
    vertical = int(p.cfg["height"]) > int(p.cfg["width"])
    W, H = (1080, 1920) if vertical else (1280, 720)
    img = opt("--image") or th.get("bg_image")
    t = opt("--time") or th.get("bg_time")
    vid = opt("--video")
    bg = p.build / "thumb-bg.png"
    if img and Path(img).exists():
        subprocess.run([FFMPEG, "-v", "error", "-y", "-i", img, "-frames:v", "1", str(bg)], check=True)
    else:
        if not vid:
            c = sorted(p.out.glob("*-final.mp4"), key=lambda f: f.stat().st_mtime)
            vid = str(c[-1]) if c else None
        if vid and t not in (None, ""):
            subprocess.run([FFMPEG, "-v", "error", "-y", "-ss", str(t), "-i", vid, "-frames:v", "1", str(bg)], check=True)
        else:
            panels = sorted(p.panels.glob("*.*"))
            if not panels:
                sys.exit("!! no background: pick an image, or render the video and give a time")
            subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(panels[0]), "-frames:v", "1", str(bg)], check=True)
    font = ff_escape_path(p.cfg.get("caption_font_file") or DEFAULT_CAPTION_FONT)
    color = (th.get("color") or p.cfg.get("accent") or "#f2c14e").lstrip("#")
    l1, l2, badge = th.get("line1") or p.data.get("title") or "", th.get("line2") or "", th.get("badge") or ""
    s1 = int(H * (0.075 if vertical else 0.15)); s2 = int(s1 * 0.85); sb = int(s1 * 0.6)
    x = "(w-text_w)/2" if vertical else str(int(W * 0.04))
    y1 = int(H * (0.08 if vertical else 0.10))
    parts = [f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}",
             f"drawbox=x=0:y=0:w=iw:h=ih:color=black@0.25:t=fill"]
    if not vertical:
        parts.append(f"drawbox=x=0:y=0:w=iw*0.62:h=ih:color=black@0.35:t=fill")
    if l1:
        parts.append(f"drawtext=fontfile='{font}':text='{esc_text(l1)}':fontsize={s1}:fontcolor=0x{color}:borderw={max(4, s1 // 14)}:bordercolor=black:x={x}:y={y1}")
    if l2:
        parts.append(f"drawtext=fontfile='{font}':text='{esc_text(l2)}':fontsize={s2}:fontcolor=white:borderw={max(4, s2 // 14)}:bordercolor=black:x={x}:y={y1 + int(s1 * 1.25)}")
    if badge:
        yb = y1 + int(s1 * 1.25) + int(s2 * 1.45)
        parts.append(f"drawtext=fontfile='{font}':text='{esc_text(badge)}':fontsize={sb}:fontcolor=white:box=1:boxcolor=0xe53935@0.95:boxborderw={sb // 3}:x={x}:y={yb}")
    out = p.out / f"{p.slug()}-thumbnail.jpg"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(bg), "-vf", ",".join(parts), "-q:v", "2", str(out)], check=True)
    print(f"DONE {out}")


if __name__ == "__main__":
    main()
