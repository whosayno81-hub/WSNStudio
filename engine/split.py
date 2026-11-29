"""Cuts each section recording (voiceover/<section>.wav) into one WAV per beat (assets/vo/<beat>.wav).

ffmpeg finds every pause; a small dynamic-programming search picks the N-1 pauses that best match the
expected length of each beat (from its character count), preferring long pauses.
Per-beat manual fixes: beat.cut_start / beat.cut_end (seconds, + or -) in project.json shift that beat's cut.
Lines flagged "!!" in the report are worth a listen.

Usage: python -I split.py <project> [section_id ...]
"""
import re, subprocess, sys
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # -I mode ignores the script folder
from common import Project, FFMPEG, dur, weight, section_wav


def silences(p, noise, d):
    err = subprocess.run([FFMPEG, "-hide_banner", "-i", str(p), "-af", f"silencedetect=noise={noise}dB:d={d}", "-f", "null", "-"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    st = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    total = dur(p)
    en += [total] * (len(st) - len(en))
    return [(max(0.0, a), b) for a, b in zip(st, en)], total


def plan_cuts(wav, texts, noise, minp):
    for d in (minp, 0.18, 0.12):
        sil, total = silences(wav, noise, d)
        s0 = sil[0][1] if sil and sil[0][0] < 0.05 else 0.0
        s1 = sil[-1][0] if sil and sil[-1][1] >= total - 0.05 else total
        cands = [(a, b) for a, b in sil if a > s0 + 0.2 and b < s1 - 0.2]
        if len(cands) >= len(texts) - 1:
            break
    else:
        raise ValueError(f"{wav.name}: only {len(cands)} pauses for {len(texts)} beats - regenerate with clearer pauses between sentences")
    n, k = len(texts), len(cands)
    w = [max(1, weight(t)) for t in texts]
    exp = [(s1 - s0) * x / sum(w) for x in w]
    if n == 1:
        return [(s0, s1)], s0, s1, exp
    INF = float("inf")

    def seg_cost(j, a, b):
        return 6 * ((b - a - exp[j]) / exp[j]) ** 2

    def bonus(c):
        a, b = cands[c]
        return -1.5 * min(b - a, 1.6)

    dp = [[INF] * k for _ in range(n - 1)]
    back = [[-1] * k for _ in range(n - 1)]
    for c in range(k):
        dp[0][c] = seg_cost(0, s0, cands[c][0]) + bonus(c)
    for j in range(1, n - 1):
        for c in range(j, k):
            best, arg = INF, -1
            for q in range(j - 1, c):
                if dp[j - 1][q] == INF:
                    continue
                v = dp[j - 1][q] + seg_cost(j, cands[q][1], cands[c][0])
                if v < best:
                    best, arg = v, q
            if arg >= 0:
                dp[j][c] = best + bonus(c)
                back[j][c] = arg
    last = n - 2
    c_end = min(range(k), key=lambda c: dp[last][c] + seg_cost(n - 1, cands[c][1], s1) if dp[last][c] < INF else INF)
    picks = [c_end]
    for j in range(last, 0, -1):
        picks.append(back[j][picks[-1]])
    picks.reverse()
    segs, start = [], s0
    for c in picks:
        segs.append((start, cands[c][0]))
        start = cands[c][1]
    segs.append((start, s1))
    return segs, s0, s1, exp


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    p = Project(sys.argv[1])
    only = set(sys.argv[2:])
    cfg = p.cfg
    speed = float(cfg.get("speed", 1.0))
    report, written, errors = [], 0, 0
    for sec in p.sections:
        sid = sec["id"]
        if only and sid not in only:
            continue
        beats = p.beats_of(sid)
        beats = [b for b in beats if (b.get("vo") or "").strip()]
        if not beats:
            continue
        wav = section_wav(p, sid)
        if not wav:
            report.append(f"!! {sid}: no recording in voiceover/ - skipped")
            errors += 1
            continue
        try:
            segs, s0, s1, exp = plan_cuts(wav, [b["vo"] for b in beats], float(cfg["noise_db"]), float(cfg["min_pause"]))
        except ValueError as e:
            report.append(f"!! {e}")
            errors += 1
            continue
        report.append(f"== {wav.name}: {len(beats)} beats, speech {s0:.2f}-{s1:.2f}s")
        total = dur(wav)
        for b, (a, e2), e in zip(beats, segs, exp):
            a2 = max(0.0, a - 0.06 + float(b.get("cut_start") or 0))
            b2 = min(total, e2 + 0.12 + float(b.get("cut_end") or 0))
            af = f"afade=t=in:d=0.02,areverse,afade=t=in:d=0.04,areverse"
            if abs(speed - 1.0) > 1e-3:
                af += f",atempo={speed}"
            subprocess.run([FFMPEG, "-v", "error", "-y", "-ss", f"{a2:.3f}", "-to", f"{b2:.3f}", "-i", str(wav),
                            "-af", af, "-ar", "24000", "-ac", "1", str(p.vo / f"{b['id']}.wav")], check=True)
            written += 1
            r = (e2 - a) / e if e else 1
            flag = "!!" if not 0.65 < r < 1.5 else "  "
            report.append(f"{flag} {b['id']}  {a2:7.2f}-{b2:7.2f}  {b2 - a2:5.1f}s (expected {e:4.1f}s)  {b['vo'][:40]}")
    txt = "\n".join(report)
    (p.voiceover / "split-report.txt").write_text(txt, encoding="utf-8")
    print(txt)
    print(f"\n{written} beat WAVs written to assets/vo/" + (f"  ({errors} section problems)" if errors else ""))
    if errors and not written:
        sys.exit(1)


if __name__ == "__main__":
    main()
