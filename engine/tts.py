"""Generates section voice files without a browser.

Engines:
  edge    Microsoft Edge neural voices (free, no key). Needs: pip install edge-tts
          voices: hi-IN-MadhurNeural (male), hi-IN-SwaraNeural (female)
  gemini  Gemini API TTS (free tier with daily limits). Key in env GEMINI_API_KEY (the app passes it).
          voices: Puck, Charon, Kore, Fenrir, Aoede … ; style text is sent as an instruction.

Writes voiceover/<section>.wav (one file per section, same as an AI Studio download).

Usage: python -I tts.py <project> <edge|gemini> <voice> [--style "..."] [--rate +0%] [--model gemini-2.5-flash-preview-tts] [section ...]
"""
import asyncio, base64, json, os, subprocess, sys, urllib.request, urllib.error, wave
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # -I mode ignores the script folder
from common import Project, FFMPEG


def args_after(flag, default):
    if flag in sys.argv:
        i = sys.argv.index(flag)
        v = sys.argv[i + 1]
        del sys.argv[i:i + 2]
        return v
    return default


def section_text(p, sid):
    # ONE paragraph per section (AI Studio stops at the first blank line; keep the same rule everywhere)
    return " ".join((b.get("vo") or "").strip() for b in p.beats_of(sid) if (b.get("vo") or "").strip())


def edge(text, voice, rate, out):
    try:
        import edge_tts
    except ImportError:
        sys.exit("!! edge-tts is not installed. Run:  pip install edge-tts")
    mp3 = out.with_suffix(".mp3")

    async def go():
        await edge_tts.Communicate(text, voice, rate=rate).save(str(mp3))
    asyncio.run(go())
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(mp3), "-ar", "24000", "-ac", "1", str(out)], check=True)
    mp3.unlink(missing_ok=True)


def gemini(text, voice, style, model, out):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        sys.exit("!! No Gemini API key. Add it in Settings > API keys (free key from aistudio.google.com/apikey)")
    prompt = f"{style}:\n{text}" if style else text
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                 data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            res = json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"!! Gemini API error {e.code}: {e.read().decode(errors='replace')[:400]}")
    part = res["candidates"][0]["content"]["parts"][0]["inlineData"]
    pcm = base64.b64decode(part["data"])
    rate = 24000
    mt = part.get("mimeType", "")
    if "rate=" in mt:
        rate = int(mt.split("rate=")[1].split(";")[0])
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)


def main():
    style = args_after("--style", "")
    rate = args_after("--rate", "+0%")
    model = args_after("--model", "gemini-2.5-flash-preview-tts")
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    p = Project(sys.argv[1])
    eng, voice = sys.argv[2], sys.argv[3]
    only = set(sys.argv[4:])
    done = 0
    for s in p.sections:
        sid = s["id"]
        if only and sid not in only:
            continue
        text = section_text(p, sid)
        if not text:
            continue
        out = p.voiceover / f"{sid}.wav"
        st = s.get("voice_style") or style
        print(f"{sid}: {len(text)} chars -> {eng}:{voice}", flush=True)
        if eng == "edge":
            edge(text, voice, rate, out)
        else:
            gemini(text, voice, st, model, out)
        done += 1
        print(f"   wrote voiceover/{out.name}", flush=True)
    print(f"{done} section voice files written")


if __name__ == "__main__":
    main()
