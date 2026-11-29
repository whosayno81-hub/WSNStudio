"""Shared helpers for the Who Said Studio engine scripts.

Every script takes the project folder as its first argument and reads:
  <project>/project.json        (written by the app: sections, beats, metadata …)
  <project>/build/config.json   (written by the app before each run: resolved presets and tool settings)
Tool paths come from the environment (WSS_FFMPEG / WSS_FFPROBE), falling back to PATH.
"""
import json, os, re, subprocess, sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    sys.stderr.reconfigure(encoding="utf-8", line_buffering=True)
except Exception:
    pass

FFMPEG = os.environ.get("WSS_FFMPEG") or "ffmpeg"
FFPROBE = os.environ.get("WSS_FFPROBE") or "ffprobe"
REPO_BUNDLED_FONT = Path(__file__).resolve().parent.parent / "app" / "Assets" / "Fonts" / "NotoSansDevanagariUI-Regular.ttf"
DEFAULT_CAPTION_FONT = str(REPO_BUNDLED_FONT if REPO_BUNDLED_FONT.exists() else "C:/Windows/Fonts/Nirmala.ttc")

DEFAULT_CFG = {
    "fps": 30, "width": 1920, "height": 1080, "target_seconds": 0, "lock_to_target": False,
    "cps": 12.0, "speed": 1.0, "lead": 1.0, "tail": 3.0, "gap": 0.45, "section_gap": 1.0, "min_gap": 0.2,
    "noise_db": -35.0, "min_pause": 0.25, "max_clip_seconds": 10.0,
    "caption_font_file": DEFAULT_CAPTION_FONT, "caption_font_family": "Noto Sans Devanagari UI", "caption_size": 0, "caption_max_chars": 44,
    "watermark": "", "music_volume": 0.12, "crf_final": 19, "crf_preview": 26, "accent": "#f2c14e",
}


class Project:
    def __init__(self, root):
        self.root = Path(root).resolve()
        pj = self.root / "project.json"
        if not pj.exists():
            sys.exit(f"!! project.json not found in {self.root}")
        self.data = json.loads(pj.read_text(encoding="utf-8-sig"))
        cfgp = self.root / "build" / "config.json"
        self.cfg = dict(DEFAULT_CFG)
        if cfgp.exists():
            self.cfg.update(json.loads(cfgp.read_text(encoding="utf-8-sig")))
        self.voiceover = self.root / "voiceover"
        self.assets = self.root / "assets"
        self.vo = self.assets / "vo"
        self.panels = self.assets / "panels"
        self.clips = self.assets / "clips"
        self.audio = self.assets / "audio"
        self.build = self.root / "build"
        self.out = self.root / "out"
        for d in (self.voiceover, self.vo, self.panels, self.clips, self.audio, self.build, self.out):
            d.mkdir(parents=True, exist_ok=True)

    @property
    def sections(self):
        return self.data.get("sections") or []

    @property
    def beats(self):
        return [b for b in (self.data.get("beats") or []) if (b.get("vo") or "").strip() or b.get("bg") in ("title", "map")]

    def beats_of(self, sid):
        return [b for b in self.beats if b.get("section") == sid]

    def slug(self):
        return self.data.get("name") or self.root.name

    def save(self):
        (self.root / "project.json").write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def dur(p):
    out = subprocess.check_output([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)])
    return float(out.decode().strip() or 0)


def nchars(t):
    return len(re.sub(r"\s", "", t or ""))


def weight(t):
    """characters spoken + extra for the pauses that '...' and sentence ends add"""
    t = t or ""
    return len(re.sub(r"[\s,.!?।…'\"]", "", t)) + 6 * t.count("...") + 6 * t.count("…") + 3 * len(re.findall(r"[।?!]", t))


def chunks(text, maxc=44):
    """Caption chunks: split on punctuation, then wrap to maxc characters, merging tiny tails."""
    parts = [p.strip() for p in re.split(r"(?<=[,।?!—…])\s+", text or "") if p.strip()]
    out = []
    for p in parts:
        cur = ""
        for w in p.split():
            if cur and len(cur) + 1 + len(w) > maxc:
                out.append(cur); cur = w
            else:
                cur = f"{cur} {w}".strip()
        if cur:
            out.append(cur)
    merged = []
    for c in out:
        if merged and len(c) < 12 and len(merged[-1]) + len(c) < maxc + 10:
            merged[-1] += " " + c
        else:
            merged.append(c)
    return merged


def find_asset(p, name):
    """Flow clip beats Flow image beats nothing. Returns (relative path inside assets/, clip seconds or None)."""
    c = p.clips / f"{name}.mp4"
    if c.exists():
        return f"clips/{name}.mp4", dur(c)
    for ext in ("jpg", "png", "jpeg", "webp"):
        f = p.panels / f"{name}.{ext}"
        if f.exists():
            return f"panels/{name}.{ext}", None
    return None, None


def section_wav(p, sid):
    for ext in ("wav", "mp3", "m4a", "ogg"):
        f = p.voiceover / f"{sid}.{ext}"
        if f.exists():
            return f
    return None


def mmss(s):
    m, s = divmod(max(0.0, s), 60)
    return f"{int(m)}:{s:05.2f}"


def ff_escape_path(p):
    """Path for ffmpeg filter arguments (subtitles=, fontfile=): forward slashes, escaped drive colon."""
    return str(p).replace("\\", "/").replace(":", "\\:")
