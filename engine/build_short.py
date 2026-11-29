"""FFmpeg renderer (no Remotion): builds the video straight from build/story.json.
Best for 9:16 Shorts / reels made of Flow clips and images.

- every shot becomes a segment: Flow clip (cover-cropped, slowed down to fill its slot, min 0.6x)
  or Flow image (slow Ken Burns zoom), or a dark placeholder
- beat voices are placed at their exact timeline slot; background music under them
- Devanagari captions + per-beat overlay text + watermark are burnt in with an ASS subtitle file

Usage: python -I build_short.py <project> [--preview]
Output: out/<name>-final.mp4  (or out/<name>-preview.mp4 at half size)
"""
import json, subprocess, sys
from pathlib import Path
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # -I mode ignores the script folder
from common import Project, FFMPEG, DEFAULT_CAPTION_FONT, ff_escape_path


def ass_time(s):
    s = max(0.0, s)
    h = int(s // 3600); m = int(s % 3600 // 60); sec = s % 60
    return f"{h}:{m:02d}:{sec:05.2f}"


def ass_color(hexc):
    h = hexc.lstrip("#")
    if len(h) != 6:
        h = "f2c14e"
    return f"&H00{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def ass_text(t):
    return t.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", "\\N")


def write_ass(story, path, W, H, cfg):
    fps = story["fps"]
    vertical = H > W
    cap = int(story.get("captionSize") or 0) or (int(H * 0.045) if vertical else int(H * 0.048))
    big = int(H * (0.06 if vertical else 0.09))
    acc = ass_color(story.get("accent") or "#f2c14e")
    font_name = cfg.get("caption_font_family") or "Noto Sans Devanagari UI"
    cap_margin = int(H * (0.22 if vertical else 0.06))
    lines = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Cap,{font_name},{cap},&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,3,{max(2, cap // 10)},0,2,{int(W*0.06)},{int(W*0.06)},{cap_margin},1",
        f"Style: Big,{font_name},{big},{acc},&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,{max(3, big // 14)},{max(2, big // 20)},8,{int(W*0.05)},{int(W*0.05)},{int(H*(0.12 if vertical else 0.10))},1",
        f"Style: Sub,{font_name},{int(big*0.55)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,{max(2, big // 20)},1,8,{int(W*0.05)},{int(W*0.05)},{int(H*(0.12 if vertical else 0.10)) + int(big*1.25)},1",
        f"Style: Mark,{font_name},{int(H*0.022)},&H90FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,2,0,1,1,0,3,{int(W*0.03)},{int(W*0.03)},{int(H*0.025)},1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    total = story["total"] / fps
    for l in story["lines"]:
        t0 = l["from"] / fps
        for c in l["captions"]:
            lines.append(f"Dialogue: 1,{ass_time(t0 + c['start'])},{ass_time(t0 + c['end'] + 0.08)},Cap,,0,0,0,,{{\\fad(80,60)}}{ass_text(c['text'])}")
        if l.get("overlayText"):
            end = t0 + l["dur"] - 0.1
            lines.append(f"Dialogue: 2,{ass_time(t0 + 0.15)},{ass_time(end)},Big,,0,0,0,,{{\\fad(200,200)\\t(0,250,\\fscx100\\fscy100)\\fscx120\\fscy120}}{ass_text(l['overlayText'])}")
            if l.get("overlaySub"):
                lines.append(f"Dialogue: 2,{ass_time(t0 + 0.45)},{ass_time(end)},Sub,,0,0,0,,{{\\fad(200,200)}}{ass_text(l['overlaySub'])}")
    if story.get("watermark"):
        lines.append(f"Dialogue: 0,{ass_time(0)},{ass_time(total)},Mark,,0,0,0,,{ass_text(story['watermark'])}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")


def segment(p, shot, out, W, H, fps, idx):
    n = shot["frames"]
    secs = n / fps
    asset = shot.get("asset")
    common = ["-an", "-r", str(fps), "-frames:v", str(n), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(out)]
    if asset and asset.endswith(".mp4"):
        src = p.assets / asset
        rate = 1.0
        if shot.get("clipLen"):
            rate = max(0.6, min(1.0, shot["clipLen"] / secs))
        vf = f"setpts=PTS/{rate:.4f},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps},setsar=1"
        cmd = [FFMPEG, "-v", "error", "-y", "-stream_loop", "-1", "-i", str(src), "-vf", vf] + common
    elif asset:
        src = p.assets / asset
        zin = idx % 2 == 0
        z = f"1.0+0.12*on/{n}" if zin else f"1.12-0.12*on/{n}"
        vf = (f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},"
              f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={fps},setsar=1")
        cmd = [FFMPEG, "-v", "error", "-y", "-i", str(src), "-vf", vf] + common
    else:
        cmd = [FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x101a28:s={W}x{H}:r={fps}:d={secs + 0.1:.3f}", "-vf", "setsar=1"] + common
    subprocess.run(cmd, check=True)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    p = Project(sys.argv[1])
    preview = "--preview" in sys.argv
    sj = p.build / "story.json"
    if not sj.exists():
        sys.exit("!! build/story.json missing - run Prepare Data first")
    story = json.loads(sj.read_text(encoding="utf-8"))
    fps = story["fps"]
    W, H = story["width"], story["height"]
    if preview:
        W, H = W // 2 // 2 * 2, H // 2 // 2 * 2
    tmp = p.build / "segments"
    tmp.mkdir(exist_ok=True)
    for f in tmp.glob("*.mp4"):
        f.unlink()
    shots = []
    for l in story["lines"]:
        if l["shots"]:
            shots += l["shots"]
        else:
            shots.append(dict(name=l["id"], frames=l["frames"], asset=None, clipLen=None))
    listing = []
    for i, s in enumerate(shots):
        out = tmp / f"{i:04d}.mp4"
        segment(p, s, out, W, H, fps, i)
        listing.append(f"file '{out.as_posix()}'")
        print(f"segment {i + 1}/{len(shots)} {s['name']} {s['frames']}f {s.get('asset') or 'placeholder'}", flush=True)
    (tmp / "list.txt").write_text("\n".join(listing), encoding="utf-8")
    silent = p.build / "video-silent.mp4"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(tmp / "list.txt"), "-c", "copy", str(silent)], check=True)

    # audio: voices at their slots + music
    total = story["total"] / fps
    inputs, filters, labels = [], [], []
    k = 0
    for l in story["lines"]:
        if l.get("file"):
            inputs += ["-i", str(p.assets / l["file"])]
            ms = int(round((l["from"] / fps + l["voiceAt"]) * 1000))
            filters.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms}[v{k}]")
            labels.append(f"[v{k}]"); k += 1
    music = p.audio / "music.wav"
    if music.exists():
        inputs += ["-i", str(music)]
        vol = float(story.get("musicVolume") or 0.12)
        filters.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,volume={vol},afade=t=out:st={max(0, total - 3):.2f}:d=3[m]")
        labels.append("[m]"); k += 1
    mixwav = p.build / "mix.wav"
    if labels:
        filters.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:dropout_transition=0,atrim=0:{total:.3f},apad=whole_dur={total:.3f}[out]")
        subprocess.run([FFMPEG, "-v", "error", "-y"] + inputs + ["-filter_complex", ";".join(filters), "-map", "[out]", "-ar", "48000", str(mixwav)], check=True)
    else:
        subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo", "-t", f"{total:.3f}", str(mixwav)], check=True)

    ass = p.build / "captions.ass"
    write_ass(story, ass, W, H, p.cfg)
    name = p.slug()
    out = p.out / (f"{name}-preview.mp4" if preview else f"{name}-final.mp4")
    crf = str(p.cfg.get("crf_preview" if preview else "crf_final", 20))
    font_file = p.cfg.get("caption_font_file") or DEFAULT_CAPTION_FONT
    font_dir = Path(font_file).parent
    vf = f"subtitles='{ff_escape_path(ass)}':fontsdir='{ff_escape_path(font_dir)}'"
    subprocess.run([FFMPEG, "-v", "error", "-stats", "-y", "-i", str(silent), "-i", str(mixwav), "-vf", vf, "-c:v", "libx264", "-preset", "medium",
                    "-crf", crf, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
    print(f"DONE {out}")


if __name__ == "__main__":
    main()
