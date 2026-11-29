"""Builds build/story.json (timeline for the Remotion renderer and the FFmpeg short builder)
plus out/timestamps.txt and out/chapters.txt.

Per beat: speech = real WAV length (assets/vo/<id>.wav) or an estimate from characters / cps.
Total = lead + speech + gaps + tail. With lock_to_target the gaps are stretched or squeezed so the film
lands exactly on target_seconds. Beats longer than max_clip_seconds get extra shots <id>-2, <id>-3 …
Background per shot: assets/clips/<shot>.mp4 > assets/panels/<shot>.jpg|png > placeholder.

Usage: python -I prepare.py <project>
"""
import json, math, sys
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # -I mode ignores the script folder
from common import Project, dur, nchars, chunks, find_asset, mmss


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    p = Project(sys.argv[1])
    cfg, d = p.cfg, p.data
    FPS = int(cfg["fps"])
    CPS = float(cfg["cps"]) * float(cfg.get("speed", 1.0))
    LEAD, TAIL = float(cfg["lead"]), float(cfg["tail"])
    GAP, SGAP, MINGAP = float(cfg["gap"]), float(cfg["section_gap"]), float(cfg["min_gap"])
    MAXCLIP = float(cfg["max_clip_seconds"])
    beats = p.beats
    if not beats:
        sys.exit("!! project has no beats - import a script first")
    sec_title = {s["id"]: (s.get("chapter_title") or s.get("name") or s["id"]) for s in p.sections}

    rows, real = [], 0
    for i, b in enumerate(beats):
        wav = p.vo / f"{b['id']}.wav"
        if wav.exists():
            speech, file = dur(wav), f"vo/{b['id']}.wav"; real += 1
        elif (b.get("vo") or "").strip():
            speech, file = nchars(b["vo"]) / CPS, None
        else:
            speech, file = float(b.get("hold_seconds") or 3.0), None
        nxt = beats[i + 1]["section"] if i + 1 < len(beats) else None
        gap = 0.0 if nxt is None else (SGAP if nxt != b["section"] else GAP)
        rows.append(dict(id=b["id"], section=b["section"], text=b.get("vo") or "", file=file, speech=round(speech, 3), gap=gap,
                         bg=b.get("bg") or "flow", overlay=b.get("overlay") or "", overlayText=b.get("overlay_text") or "",
                         overlaySub=b.get("overlay_sub") or "", prompts=[x for x in (b.get("visual"), b.get("visual2")) if x]))

    speech_sum = sum(r["speech"] for r in rows)
    gap_sum = sum(r["gap"] for r in rows) or 1.0
    target = float(cfg.get("target_seconds") or 0)
    scale = 1.0
    if cfg.get("lock_to_target") and target > 0:
        room = target - LEAD - TAIL - speech_sum
        if room < MINGAP * (len(rows) - 1):
            over = MINGAP * (len(rows) - 1) - room
            sys.exit(f"!! Narration is {over:.1f} s too long for {mmss(target)} - trim text, raise speed, or untick lock_to_target (speech {speech_sum:.1f} s)")
        scale = room / gap_sum
        for r in rows:
            r["gap"] *= scale
        if scale > 3:
            print(f"!! narration is short: gaps stretched x{scale:.1f} - consider adding a beat (speech {speech_sum:.1f} s)")
        TOTAL = round(target * FPS)
    else:
        TOTAL = round((LEAD + speech_sum + sum(r["gap"] for r in rows) + TAIL) * FPS)

    t = LEAD
    for i, r in enumerate(rows):
        start = 0.0 if i == 0 else t
        t += r["speech"] + r["gap"]
        r["from"] = round(start * FPS)
        r["voiceAt"] = round(LEAD if i == 0 else 0.0, 3)
    maxc = int(cfg.get("caption_max_chars") or 44)
    for i, r in enumerate(rows):
        nxt = rows[i + 1]["from"] if i + 1 < len(rows) else TOTAL
        r["frames"] = max(1, nxt - r["from"])
        r["dur"] = round(r["frames"] / FPS, 3)
        r["at"] = round(r["from"] / FPS, 3)
        # shots
        shots = []
        if r["bg"] == "flow":
            n = max(1, math.ceil((r["frames"] - 15) / (MAXCLIP * FPS)))
            off = 0
            for k in range(n):
                fr = r["frames"] // n + (1 if k < r["frames"] % n else 0)
                base = r["prompts"][0] if r["prompts"] else ""
                prompt = r["prompts"][k] if k < len(r["prompts"]) else (base + " Alternate angle, closer framing.")
                name = r["id"] if k == 0 else f"{r['id']}-{k + 1}"
                asset, clip_len = find_asset(p, name)
                shots.append(dict(name=name, offset=off, frames=fr, prompt=prompt, asset=asset, clipLen=clip_len))
                off += fr
        r["shots"] = shots
        cs = chunks(r["text"], maxc)
        tot = sum(nchars(c) for c in cs) or 1
        acc, caps = r["voiceAt"], []
        for c in cs:
            dd = r["speech"] * nchars(c) / tot
            caps.append({"text": c, "start": round(acc, 3), "end": round(acc + dd, 3)}); acc += dd
        r["captions"] = caps
        r["sectionTitle"] = sec_title.get(r["section"], "")
        r.pop("gap")
    assert sum(r["frames"] for r in rows) == TOTAL

    th = d.get("thumbnail") or {}
    story = {
        "fps": FPS, "width": int(cfg["width"]), "height": int(cfg["height"]), "total": TOTAL,
        "title": d.get("title") or "", "watermark": cfg.get("watermark") or "", "accent": cfg.get("accent") or "#f2c14e",
        "musicVolume": float(cfg.get("music_volume") or 0.12),
        "music": (p.audio / "music.wav").exists(), "sfx": (p.audio / "whoosh.wav").exists(),
        "captionSize": int(cfg.get("caption_size") or 0),
        "thumbnail": {"line1": th.get("line1") or d.get("title") or "", "line2": th.get("line2") or "", "badge": th.get("badge") or "",
                      "color": th.get("color") or cfg.get("accent") or "#f2c14e"},
        "lines": rows,
    }
    (p.build / "story.json").write_text(json.dumps(story, ensure_ascii=False, indent=1), encoding="utf-8")

    ts = [f"{r['id']:10} {mmss(r['at'])} - {mmss(r['at'] + r['dur'])}  ({r['dur']:.1f}s)  {r['bg']:5}  "
          + (" + ".join(f"{s['name']}={s['asset'] or 'MISSING'}" for s in r["shots"]) or "-") for r in rows]
    (p.out / "timestamps.txt").write_text("\n".join(ts), encoding="utf-8")
    chap, seen = [], set()
    for r in rows:
        if r["section"] not in seen:
            seen.add(r["section"])
            m, s = divmod(int(r["at"]), 60)
            chap.append(f"{m}:{s:02d} {r['sectionTitle']}")
    (p.out / "chapters.txt").write_text("\n".join(chap), encoding="utf-8")

    allshots = [s for r in rows for s in r["shots"]]
    have = sum(1 for s in allshots if s["asset"])
    print(f"story.json: {len(rows)} beats, voice {real}/{len(rows)}, visuals {have}/{len(allshots)}; "
          f"speech {speech_sum:.1f}s, gap scale x{scale:.2f}, total {TOTAL / FPS:.2f}s ({TOTAL} frames @ {FPS} fps)")
    if have < len(allshots):
        print(f"!! {len(allshots) - have} shots still missing (placeholders will render)")
    if real < len(rows):
        print(f"!! {len(rows) - real} beats have no voice yet (timing is estimated)")


if __name__ == "__main__":
    main()
