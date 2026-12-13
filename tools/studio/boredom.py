#!/usr/bin/env python3
"""boredom.py — pre-publish boredom detector (Studio OS, 13 Dec 2026).

Two checks on a finished voice track (words.json from engine_v2) and the reel timeline:
1. Novelty clock: every 2 s window before 60% of the runtime needs something new:
   a content word not heard before, or a cut. A window with neither is flagged.
2. Restatement guard: a sentence whose content words mostly repeat earlier sentences
   (3+ content words, overlap >= 0.6, before 60% of the runtime; verdict and payoff repeats at the end are intended), or a denial line ("ليس ... ولا ...", "لا ... ولا ...") before the
   answer starts (first 40% of the runtime), is flagged.
Basis: R11's YouTube curve lost 21% of viewers during a restatement + denial line (13 Dec).
These are hypotheses under test (CHANGELOG.md), not laws: flags are warnings, fix or justify.

Usage: python3 boredom.py rNN [--offset 0.0]     exit code 0 = clean, 1 = flags
"""
import argparse, json, os, re, sys

REEL1 = "/home/claude/reel1"
VOICE = "/home/claude/voicelab"
STOP = set("""في من على إلى الى عن مع هذا هذه ذلك تلك هو هي هم ما لا لم لن إن ان أن كان كانت يكون
ثم أو او بل قد كل بعد قبل عند حتى إذا اذا لكن لكنّ و ف ب ل ك هل أي اي التي الذي الذين هنا هناك
ليس ليست ولا فقط جدا أكثر اكثر أقل اقل مثل بين كما لماذا كيف متى أين اين نعم""".split())
PUNCT = re.compile(r"[\.\،\,\؟\?\!…:؛\"«»()\-–—]+")
DENIAL = re.compile(r"(?:^|\s)(?:ليس|ليست|لا)\s+\S+(?:\s+\S+){0,3}\s+ولا\s")


def norm(w):
    w = PUNCT.sub("", w)
    w = re.sub("[ً-ْـ]", "", w)  # diacritics, tatweel
    w = w.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    for p in ("وال", "بال", "فال", "كال", "لل", "ال"):
        if w.startswith(p) and len(w) - len(p) >= 3:
            w = w[len(p):]
            break
    return w


def content(w):
    n = norm(w)
    return n if len(n) >= 3 and n not in STOP and not n.isdigit() else None


def sentences(words):
    out, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r"[\.\؟\?\!…]$", w["w"]):
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("reel"); ap.add_argument("--offset", type=float, default=0.25)  # motionkit Reel lead
    a = ap.parse_args()
    tl = json.load(open(os.path.join(REEL1, a.reel, "timeline.json")))
    words = json.load(open(os.path.join(VOICE, a.reel, "out", "words.json")))
    T = float(tl["T"]); cuts = [float(c) for c in tl.get("cuts", []) if c > 0]
    flags = []
    # 1. novelty clock
    seen, new_at = set(), []
    for w in words:
        c = content(w["w"])
        if c and c not in seen:
            seen.add(c); new_at.append(w["s"] + a.offset)
    events = sorted(new_at + cuts)
    t, limit = 0.0, 0.6 * T
    while t + 2.0 <= limit:
        if not any(t <= e < t + 2.0 for e in events):
            flags.append(f"novelty: nothing new in {t:.1f}-{t+2:.1f} s")
        t += 0.5
    # 2. restatement + denial
    prev = set()
    for s in sentences(words):
        txt = " ".join(x["w"] for x in s)
        cw = {content(x["w"]) for x in s} - {None}
        t0 = s[0]["s"] + a.offset
        if len(cw) >= 3 and prev and t0 < 0.6 * T:
            ov = len(cw & prev) / len(cw)
            if ov >= 0.6:
                flags.append(f"restatement {ov:.0%} at {t0:.1f} s: {txt}")
        if t0 < 0.4 * T and DENIAL.search(" " + PUNCT.sub(" ", txt) + " "):
            flags.append(f"denial line before the answer at {t0:.1f} s: {txt}")
        prev |= cw
    for f in flags:
        print("WARN", f)
    print(f"boredom check {a.reel}: {len(flags)} flag(s)")
    sys.exit(1 if flags else 0)


if __name__ == "__main__":
    main()
