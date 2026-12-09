"""JUWWA voice director v1: plan the delivery line by line, measure every take with phonetics, keep the best
line from each take, and flag monotone, rushed, over-acted or misread lines.

Evidence (research_notes/خطة نمو وأرباح القناة 2026/voice_variety.md):
- Monotone floor: healthy read speech F0 SD 2.48 +- 0.56 ST, monotone (PD) speakers 1.53-1.71 ST, emotional 3.82 ST
  (Rusz et al. 2011) -> neutral line REJECT < 1.7 ST, WARN < 2.0 ST; expressive lines aim 3.5-5 ST; REVIEW > 5.5 ST.
- Use trimmed pitch range (p10-p90), never max-min (Niebuhr & Skarnitzl 2019: trimmed r = .52, max-min r = .04).
- Vocal variety raises engagement and the wish to keep watching (Marty-Dugas et al. 2024, d = 0.5-0.97);
  recall rises with a contrastive accent on the key item and a silent pause just before it.
- Loudness and loudness variation carry perceived confidence (Van Zant & Berger) -> measure intensity SD.
- English articulation 4.96 +- 0.60 syl/s -> WARN "rushed" above 6.2; Arabic TTS at ~4.5 syl/s was judged slow.
- Whispered lines have no pitch: skip F0/HNR there, require intelligibility instead.
- Stereotyped repeated contours ("announcer voice") hurt attention -> flag 3+ consecutive lines with r > .9.
- ElevenLabs docs: generate more than once and select the best result; v4 tags can be stacked.

Usage
  python3 voice_director.py plan script.txt [--lang ar|en]            -> tagged text for eleven_v4 (one line per sentence)
  python3 voice_director.py pick script.txt takeA.wav takeB.wav ... --out best.wav [--lang en] [--report r.json]
script.txt: one sentence per line; optional leading tag like "[whispers] ..." and optional "*word*" to mark the key item.
"""
import argparse, difflib, json, re, subprocess, sys
import numpy as np, soundfile as sf
import parselmouth

SR = 48000
EXPRESSIVE = {"excited", "playfully", "curious", "surprised", "laughs", "dramatic"}
TAGS_ROTATION = ["curious", "confident", "playfully", "excited", "confident", "warmly", "serious"]


# ---------------------------------------------------------------- planning
def parse_script(path):
    lines = []
    for raw in open(path, encoding="utf-8").read().splitlines():
        raw = raw.strip()
        if not raw:
            continue
        tags = re.findall(r"^\s*((?:\[[^\]]+\]\s*)+)", raw)
        tag = re.findall(r"\[([^\]]+)\]", tags[0]) if tags else []
        text = re.sub(r"^\s*(?:\[[^\]]+\]\s*)+", "", raw)
        key = re.findall(r"\*([^*]+)\*", text)
        lines.append({"tags": tag, "text": text.replace("*", ""), "key": key})
    return lines


def plan(lines):
    """Rule-based register plan: hook curious, questions curious, one whispered reveal, facts confident, jokes playful,
    warnings serious, last line warm; never the same register on two consecutive lines."""
    n, prev, out = len(lines), None, []
    whisper_used = any("whispers" in l["tags"] for l in lines)
    for i, l in enumerate(lines):
        if l["tags"]:
            tag = l["tags"][0]
        elif i == 0:
            tag = "curious"
        elif i == n - 1:
            tag = "warmly"
        elif l["text"].rstrip().endswith(("?", "؟")):
            tag = "curious"
        elif re.search(r"\d|%|٪", l["text"]):
            tag = "confident"
        elif not whisper_used and 0.3 < i / n < 0.6:
            tag, whisper_used = "whispers", True
        else:
            tag = TAGS_ROTATION[i % len(TAGS_ROTATION)]
        if tag == prev and tag != "whispers" and not l["tags"]:      # explicit tags are kept: the take was voiced with them
            tag = next(t for t in TAGS_ROTATION if t != prev)
        out.append({**l, "register": tag})
        prev = tag
    return out


def tagged_text(planned):
    return "\n".join(f"[{p['register']}] {p['text']}" for p in planned)


# ---------------------------------------------------------------- measuring
def load_mono(path):
    x, sr = sf.read(path, always_2d=True)
    x = x.mean(1)
    if sr != SR:
        x = np.interp(np.linspace(0, len(x), int(len(x) * SR / sr), endpoint=False), np.arange(len(x)), x)
    return x.astype(np.float64)


def transcribe(x, lang, prompt=None, _m={}):
    from faster_whisper import WhisperModel
    if "m" not in _m:
        _m["m"] = WhisperModel("small", device="cpu", compute_type="int8")
    a16 = np.interp(np.arange(0, len(x), SR / 16000), np.arange(len(x)), x).astype(np.float32)
    segs, _ = _m["m"].transcribe(a16, language=lang, word_timestamps=True, beam_size=5, initial_prompt=prompt)
    return [{"w": w.word.strip(), "s": w.start, "e": w.end} for s in segs for w in s.words]


def nrm(t):
    t = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", t.lower())           # Arabic diacritics, dagger alef, tatweel
    t = re.sub(r"[أإآٱ]", "ا", t).replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي")
    return re.sub(r"[^\w]", "", t)


def align_lines(lines, words):
    """Map every script line to a span of transcribed words; returns [(first_idx, last_idx, match_ratio)]."""
    toks, owner = [], []
    for i, l in enumerate(lines):
        for t in l["text"].split():
            toks.append(nrm(t)); owner.append(i)
    sm = difflib.SequenceMatcher(None, toks, [nrm(w["w"]) for w in words], autojunk=False)
    t2w = {a + k: b + k for a, b, n in sm.get_matching_blocks() for k in range(n)}
    spans, head, tail = [], [], []
    for i in range(len(lines)):
        idx = [k for k, o in enumerate(owner) if o == i]
        hit = [t2w[k] for k in idx if k in t2w]
        spans.append([min(hit), max(hit), len(hit) / len(idx)] if hit else [None, None, 0.0])
        matched = [k for k in idx if k in t2w]
        head.append(matched[0] - idx[0] if matched else 0)       # script tokens before the first matched one
        tail.append(idx[-1] - matched[-1] if matched else 0)     # script tokens after the last matched one
    # v1.2 (R11): a boundary word the ASR spelled differently ("لاحظت" -> "لحظت", "الكابل" -> "الكيبل") stayed
    # outside every span, so a splice or a fade could land inside it. Give every such stray word to the
    # neighbouring line whose script is missing a token on that side. The match ratio is left as measured.
    known = [i for i, s in enumerate(spans) if s[0] is not None]
    if known:
        if head[known[0]]:
            spans[known[0]][0] = 0
        if tail[known[-1]]:
            spans[known[-1]][1] = len(words) - 1
    for i, j in zip(known, known[1:]):
        gap = spans[j][0] - spans[i][1] - 1
        if gap <= 0:
            continue
        if tail[i] and not head[j]:
            give = gap
        elif head[j] and not tail[i]:
            give = 0
        elif tail[i] and head[j]:
            give = min(gap, max(1, round(gap * tail[i] / (tail[i] + head[j]))))
        else:
            continue                                             # extra words nobody is missing: leave them out
        spans[i][1] += give
        spans[j][0] -= gap - give
    return [tuple(s) for s in spans]


def syllable_nuclei(snd, voiced_only=True):
    """de Jong & Wempe (2009)-style syllable nuclei: intensity peaks 2 dB above the dip before them,
    above a silence threshold 25 dB under the 99th percentile, voiced."""
    it = snd.to_intensity(minimum_pitch=50, time_step=0.01)
    I, t = it.values[0], it.xs()
    if len(I) < 3:
        return 0, 0.0
    thr = np.percentile(I, 99) - 25
    pitch = snd.to_pitch_ac(time_step=0.01, pitch_floor=60, pitch_ceiling=500)
    peaks = [k for k in range(1, len(I) - 1) if I[k] > I[k - 1] and I[k] >= I[k + 1] and I[k] > thr]
    kept = []
    for k in peaks:
        if not kept:
            kept.append(k); continue
        dip = I[kept[-1]:k + 1].min()
        if I[k] - dip >= 2 and I[kept[-1]] - dip >= 2:
            kept.append(k)
        elif I[k] > I[kept[-1]]:
            kept[-1] = k
    if voiced_only:
        kept = [k for k in kept if (pitch.get_value_at_time(t[k]) or 0) > 0]
    phon = float((I > thr).sum() * 0.01)
    return len(kept), phon


def line_metrics(x, s, e, register):
    seg = x[int(max(0, s - 0.02) * SR):int((e + 0.05) * SR)]
    snd = parselmouth.Sound(seg, SR)
    out = {"dur": round(e - s, 2)}
    f0 = snd.to_pitch_ac(time_step=0.01, pitch_floor=60, pitch_ceiling=500).selected_array["frequency"]
    f0 = f0[f0 > 0]
    whisper = register == "whispers"
    if len(f0) >= 10 and not whisper:
        st = 12 * np.log2(f0 / np.median(f0))
        out.update(f0_med=round(float(np.median(f0)), 1), f0_sd_st=round(float(st.std()), 2),
                   range_p10_p90_st=round(float(np.percentile(st, 90) - np.percentile(st, 10)), 2),
                   contour=np.interp(np.linspace(0, len(st) - 1, 20), np.arange(len(st)), st).round(2).tolist())
        h = snd.to_harmonicity_cc(time_step=0.01, minimum_pitch=60).values
        h = h[h > -200]
        out["hnr_db"] = round(float(h.mean()), 1) if len(h) else None
    syl, phon = syllable_nuclei(snd, voiced_only=not whisper)
    out["syl_per_s"] = round(syl / phon, 2) if phon > 0.3 else None
    it = snd.to_intensity(minimum_pitch=60, time_step=0.01).values[0]
    loud = it[it > np.percentile(it, 99) - 25]
    out["int_sd_db"] = round(float(loud.std()), 2) if len(loud) else None
    return out


def judge(m, register, lang, match):
    flags, score = [], 0.0
    # v1.1: Arabic ASR spelling drift (hamza/ta-marbuta/shadda) produced false "misread" rejects on R08/R09;
    # a real misread is rare and differs between takes, so hard-reject only on a very low match.
    if match < 0.5:
        flags.append(f"REJECT misread ({match:.2f})"); score -= 10
    elif match < 0.85:
        flags.append(f"REVIEW asr-mismatch ({match:.2f}): verify by ear/transcript"); score -= 1
    if register != "whispers":
        sd = m.get("f0_sd_st")
        if sd is None:
            flags.append("REJECT no pitch"); score -= 10
        else:
            target = (3.5, 5.0) if register in EXPRESSIVE else (2.2, 4.0)
            if register not in EXPRESSIVE and sd < 1.7:
                flags.append(f"REJECT monotone {sd} ST"); score -= 6
            elif sd < (2.5 if register in EXPRESSIVE else 2.0):
                flags.append(f"WARN flat {sd} ST"); score -= 2
            if register not in EXPRESSIVE and sd > 5.5:
                flags.append(f"REVIEW over-acted {sd} ST"); score -= 2
            score -= abs(sd - np.clip(sd, *target))            # distance from the register's target band
        if m.get("hnr_db") is not None and m["hnr_db"] < 8:
            flags.append(f"WARN rough voice HNR {m['hnr_db']}"); score -= 1
    r = m.get("syl_per_s")
    if r:
        if lang == "en" and r > 6.2:
            flags.append(f"WARN rushed {r} syl/s"); score -= 1.5
        if lang == "ar" and r < 4.5:
            flags.append(f"WARN slow {r} syl/s"); score -= 1
        if r > 7.0:
            flags.append(f"WARN rushed {r} syl/s"); score -= 1.5
    if m.get("int_sd_db"):
        score += min(m["int_sd_db"], 8) / 8                     # loudness variation reads as confidence
    return round(score + match, 3), flags


def stereotype(chosen):
    """3+ consecutive non-whisper lines whose normalised F0 contours correlate > .9 = announcer pattern."""
    run, worst = 1, 1
    for a, b in zip(chosen, chosen[1:]):
        ca, cb = a.get("contour"), b.get("contour")
        if ca and cb and np.std(ca) > 0 and np.std(cb) > 0 and np.corrcoef(ca, cb)[0, 1] > 0.9:
            run += 1; worst = max(worst, run)
        else:
            run = 1
    return worst


# ---------------------------------------------------------------- picking
def pick(script, takes, out, lang="ar", report=None, force=None):
    lines = plan(parse_script(script))
    prompt = " ".join(l["text"] for l in lines)
    data = []
    for path in takes:
        x = load_mono(path)
        x *= 10 ** ((-20 - 20 * np.log10(np.sqrt(np.mean(x[np.abs(x) > 1e-3] ** 2)) + 1e-9)) / 20)  # same speech level
        words = transcribe(x, lang, prompt)
        spans = align_lines(lines, words)
        per = []
        for (a, b, match), l in zip(spans, lines):
            if a is None:
                per.append({"score": -99, "flags": ["REJECT line missing"], "s": None, "e": None}); continue
            m = line_metrics(x, words[a]["s"], words[b]["e"], l["register"])
            sc, fl = judge(m, l["register"], lang, match)
            per.append({**m, "score": sc, "flags": fl, "s": words[a]["s"], "e": words[b]["e"], "match": round(match, 2)})
        data.append({"path": path, "x": x, "per": per})
    choice = [int(np.argmax([d["per"][i]["score"] for d in data])) for i in range(len(lines))]
    # v1.1: --force "lineIndex:takeIndex,..." overrides the pick after a human/transcript check
    for part in (force or "").split(","):
        if ":" in part:
            li, ti = part.split(":"); choice[int(li)] = int(ti)
    # splice: each line runs from the quietest point of the pause before it to the quietest point of the pause
    # after it. v1.2 (R11): Whisper often glues a word's end to the next word's start, so the midpoint of the
    # two timestamps can sit inside a word; the lowest 20 ms of energy around the boundary is the real pause.
    # Both sides of a boundary search the same window, so two neighbouring lines of one take stay continuous.
    def quiet(x, lo, hi):
        lo = max(0.0, lo); hi = min(len(x) / SR, hi)
        win, hop = int(0.02 * SR), int(0.004 * SR)
        seg = x[int(lo * SR):int(hi * SR)]
        if len(seg) <= win:
            return (lo + hi) / 2
        r = [float(np.mean(seg[j:j + win] ** 2)) for j in range(0, len(seg) - win, hop)]
        return lo + (int(np.argmin(r)) * hop + win / 2) / SR
    pieces = []
    for i, k in enumerate(choice):
        p, x = data[k]["per"], data[k]["x"]
        s = p[i]["s"]; e = p[i]["e"]
        prev_e = p[i - 1]["e"] if i > 0 and p[i - 1]["e"] is not None else None
        next_s = p[i + 1]["s"] if i + 1 < len(lines) and p[i + 1]["s"] is not None else None
        a = 0.0 if i == 0 else quiet(x, prev_e - 0.25, s + 0.12) if prev_e is not None and prev_e <= s else max(0, s - 0.12)
        b = len(x) / SR if i == len(lines) - 1 else quiet(x, e - 0.25, next_s + 0.12) if next_s is not None and next_s >= e else e + 0.12
        seg = x[int(a * SR):int(b * SR)].copy()
        f = min(int(0.015 * SR), len(seg) // 4)
        if f:
            seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
        pieces.append(seg)
    y = np.concatenate(pieces)
    y *= 0.89 / max(1e-9, np.abs(y).max())
    sf.write(out, y, SR)
    chosen = [data[k]["per"][i] for i, k in enumerate(choice)]
    rep = {"out": out, "lines": [{"text": l["text"][:60], "register": l["register"], "take": takes[k],
                                  **{kk: vv for kk, vv in data[k]["per"][i].items() if kk not in ("contour", "s", "e")}}
                                 for i, (l, k) in enumerate(zip(lines, choice))],
           "stereotype_run": stereotype(chosen),
           "global_f0_sd_st": None}
    voiced = [c for c, l in zip(chosen, lines) if c.get("f0_sd_st") is not None]
    rep["global_f0_sd_st"] = round(float(np.mean([c["f0_sd_st"] for c in voiced])), 2) if voiced else None
    rep["registers"] = len(set(l["register"] for l in lines))
    rep["rejects"] = [r["text"] for r in rep["lines"] if any(f.startswith("REJECT") for f in r["flags"])]
    rep["pass"] = not rep["rejects"] and rep["stereotype_run"] < 3 and rep["registers"] >= 3
    if report:
        json.dump(rep, open(report, "w"), ensure_ascii=False, indent=1)
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("plan"); a.add_argument("script"); a.add_argument("--lang", default="ar")
    b = sub.add_parser("pick"); b.add_argument("script"); b.add_argument("takes", nargs="+"); b.add_argument("--out", required=True); b.add_argument("--force", default=None)
    b.add_argument("--lang", default="ar"); b.add_argument("--report")
    args = ap.parse_args()
    if args.cmd == "plan":
        print(tagged_text(plan(parse_script(args.script))))
    else:
        r = pick(args.script, args.takes, args.out, args.lang, args.report, args.force)
        for ln in r["lines"]:
            print(f"{ln['register']:10s} {ln['take'].split('/')[-1]:12s} sd={ln.get('f0_sd_st')} rate={ln.get('syl_per_s')} "
                  f"score={ln['score']} {' | '.join(ln['flags'])}  {ln['text']}")
        print(json.dumps({k: r[k] for k in ("stereotype_run", "global_f0_sd_st", "registers", "rejects", "pass")}, ensure_ascii=False))
        sys.exit(0 if r["pass"] else 1)
