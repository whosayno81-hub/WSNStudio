"""Shorts / Reels helpers.

teaser:  first N seconds of the long video as 9:16 (blurred background, sharp video in the middle,
         Hindi hook text on top, 4 s end card "पूरी कहानी देखिए YouTube पर").
small:   re-encode any video under a size limit (two-pass) for Instagram / file pickers with a 10 MB cap.

Usage: python -I teaser.py <project> teaser <seconds> ["hook text"] [video]
       python -I teaser.py <project> small <input.mp4> <MB>
"""
import subprocess, sys
from pathlib import Path
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # -I mode ignores the script folder
from common import Project, FFMPEG, DEFAULT_CAPTION_FONT, dur, ff_escape_path


def esc(t):
    return t.replace("\\", "\\\\").replace("'", "\u2019").replace(":", "\\:").replace("%", "\\%")


def teaser(p, secs, hook, vid):
    if not vid:
        c = sorted(p.out.glob("*-final.mp4"), key=lambda f: f.stat().st_mtime)
        if not c:
            sys.exit("!! render the final video first")
        vid = str(c[-1])
    font = ff_escape_path(p.cfg.get("caption_font_file") or DEFAULT_CAPTION_FONT)
    W, H = 1080, 1920
    end = 4.0
    fc = (f"[0:v]trim=0:{secs},setpts=PTS-STARTPTS,split[a][b];"
          f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=20:2,eq=brightness=-0.15[bg];"
          f"[b]scale={W}:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2[v0];"
          f"[v0]drawtext=fontfile='{font}':text='{esc(hook)}':fontsize=78:fontcolor=0xf2c14e:borderw=6:bordercolor=black:x=(w-text_w)/2:y=h*0.13[v1];"
          f"color=c=0x0b1420:s={W}x{H}:d={end}:r=30,drawtext=fontfile='{font}':text='पूरी कहानी देखिए':fontsize=96:fontcolor=white:x=(w-text_w)/2:y=h*0.40,"
          f"drawtext=fontfile='{font}':text='YouTube पर':fontsize=110:fontcolor=0xff4d4d:x=(w-text_w)/2:y=h*0.50[endv];"
          f"[v1]fps=30,format=yuv420p,setsar=1[v1f];[endv]format=yuv420p,setsar=1[endf];[v1f][endf]concat=n=2:v=1:a=0[v];"
          f"[0:a]atrim=0:{secs},asetpts=PTS-STARTPTS,afade=t=out:st={max(0, secs - 1.5)}:d=1.5[a0];"
          f"anullsrc=r=48000:cl=stereo,atrim=0:{end}[sil];[a0]aresample=48000,aformat=channel_layouts=stereo[a0s];[a0s][sil]concat=n=2:v=0:a=1[aud]")
    out = p.out / f"{p.slug()}-teaser.mp4"
    subprocess.run([FFMPEG, "-v", "error", "-stats", "-y", "-i", vid, "-filter_complex", fc, "-map", "[v]", "-map", "[aud]",
                    "-c:v", "libx264", "-crf", "21", "-preset", "medium", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)], check=True)
    print(f"DONE {out}")


def small(p, inp, mb):
    d = dur(inp)
    kbps = int(mb * 8192 * 0.93 / d) - 128
    if kbps < 200:
        sys.exit(f"!! {d:.0f}s does not fit in {mb} MB at a watchable quality")
    out = p.out / (Path(inp).stem + f"-{int(mb)}mb.mp4")
    log = str(p.build / "ffpass")
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", inp, "-c:v", "libx264", "-b:v", f"{kbps}k", "-pass", "1", "-passlogfile", log, "-an", "-f", "mp4", "NUL"], check=True)
    subprocess.run([FFMPEG, "-v", "error", "-stats", "-y", "-i", inp, "-c:v", "libx264", "-b:v", f"{kbps}k", "-pass", "2", "-passlogfile", log,
                    "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out)], check=True)
    print(f"DONE {out} ({out.stat().st_size / 1048576:.1f} MB)")


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    p = Project(sys.argv[1])
    if sys.argv[2] == "teaser":
        hook = sys.argv[4] if len(sys.argv) > 4 else (p.data.get("title") or "")
        teaser(p, float(sys.argv[3]), hook, sys.argv[5] if len(sys.argv) > 5 else None)
    else:
        small(p, sys.argv[3], float(sys.argv[4]) if len(sys.argv) > 4 else 9.5)


if __name__ == "__main__":
    main()
