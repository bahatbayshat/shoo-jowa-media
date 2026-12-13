#!/usr/bin/env python3
"""retention.py — internal drop-off monitor (Studio OS, 13 Dec 2026).

Turns a YouTube Shorts audience-retention curve (100 points, from Windsor:
fields elapsed_video_time_ratio, audience_watch_ratio, relative_retention_performance)
into an exit map aligned with the reel's words, cuts and moves, and keeps a
cross-reel event table so we can see which kinds of moments lose viewers.

Usage:
  python3 retention.py map  <curve.json> [--reel rNN] [--offset 0.0] [--top 5]
  python3 retention.py events            # pooled table over every saved curve
Curve file (saved by the run from get_data): {"video","reel","views","awr":[100],"rrp":[100]}
Aggregate platform data only; no viewer is ever tracked individually.
"""
import argparse, json, os, statistics as st, sys

REEL1 = "/home/claude/reel1"
VOICE = "/home/claude/voicelab"
RET = os.path.join(REEL1, "retention")


def load_reel(reel):
    tl = json.load(open(os.path.join(REEL1, reel, "timeline.json")))
    wp = os.path.join(VOICE, reel, "out", "words.json")
    words = json.load(open(wp)) if os.path.exists(wp) else []
    return tl, words


def exit_rates(awr, T):
    """Per-point share of remaining viewers who leave, and the same per second.
    Point i (ratio (i+1)/100) covers [i*T/100, (i+1)*T/100). The first point carries
    feed swipes and loops and the last point everyone who finishes: both are excluded."""
    seg = T / 100.0
    out = []
    for i in range(1, len(awr)):
        prev, cur = awr[i - 1], awr[i]
        share = max(0.0, (prev - cur) / prev) if prev > 0 else 0.0
        out.append({"i": i, "t0": round(i * seg, 2), "t1": round((i + 1) * seg, 2),
                    "awr": cur, "exit": share, "exit_per_s": share / seg})
    return out[:-1]


def windows(rates, T, width_s=1.5):
    """Merge points into windows of about width_s seconds; returns loss share per window."""
    seg = T / 100.0
    n = max(1, int(round(width_s / seg)))
    res = []
    for k in range(0, len(rates), n):
        chunk = rates[k:k + n]
        keep = 1.0
        for c in chunk:
            keep *= (1 - c["exit"])
        res.append({"t0": chunk[0]["t0"], "t1": chunk[-1]["t1"], "loss": 1 - keep,
                    "per_s": (1 - keep) / max(1e-6, chunk[-1]["t1"] - chunk[0]["t0"])})
    return res


def context(t0, t1, words, cuts, offset):
    said = " ".join(w["w"] for w in words if t0 <= w["s"] + offset < t1)
    near_cut = [c for c in cuts if t0 - 0.3 <= c <= t1]
    return said, near_cut


def cmd_map(a):
    cur = json.load(open(a.curve))
    reel = a.reel or cur.get("reel")
    tl, words = load_reel(reel)
    T = float(tl["T"])
    cuts = [float(c) for c in tl.get("cuts", []) if c > 0]
    rates = exit_rates(cur["awr"], T)
    wins = windows(rates, T)
    base = st.median([w["per_s"] for w in wins])
    top = sorted(wins, key=lambda w: -w["loss"])[: a.top]
    lines = [f"# Exit map {reel} (YouTube {cur['video']}, {cur.get('views','?')} views, read {cur.get('read','?')})",
             f"length {T:.2f} s; start ratio {cur['awr'][0]:.2f}; end ratio {cur['awr'][-1]:.2f}; "
             f"median loss {base*100:.1f}%/s", "", "| window | loss | x median | said | cut |", "|---|---|---|---|---|"]
    for w in sorted(top, key=lambda w: w["t0"]):
        said, nc = context(w["t0"], w["t1"], words, cuts, a.offset)
        zone = " (swipe zone)" if w["t0"] < 2.0 else (" (ending)" if w["t1"] > 0.93 * T else "")
        lines.append(f"| {w['t0']:.1f}-{w['t1']:.1f} s{zone} | {w['loss']*100:.1f}% | {w['per_s']/base if base else 0:.1f} | {said} | {', '.join(f'{c:.2f}' for c in nc)} |")
    rrp = cur.get("rrp")
    if rrp:
        thirds = [st.mean(rrp[0:33]), st.mean(rrp[33:66]), st.mean(rrp[66:100])]
        weakest = ["first", "middle", "last"][thirds.index(min(thirds))]
        lines += ["", f"relative retention vs similar videos by third: {thirds[0]:.2f} / {thirds[1]:.2f} / {thirds[2]:.2f} (weakest: {weakest} third)"]
    rep = "\n".join(lines)
    out = os.path.join(REEL1, reel, "retention_yt.md")
    open(out, "w").write(rep + "\n")
    print(rep)
    print(f"\nsaved {out}")


def cmd_events(a):
    """Pool every saved curve: mean exit per second in the 1.5 s after each event type vs all moments."""
    vids = json.load(open(os.path.join(RET, "videos.json")))
    pools = {"cut": [], "line_start": [], "all": []}
    for f in sorted(os.listdir(RET)):
        if not (f.startswith("yt_") and f.endswith(".json")):
            continue
        cur = json.load(open(os.path.join(RET, f)))
        reel = cur.get("reel") or vids.get(cur["video"])
        try:
            tl, words = load_reel(reel)
        except FileNotFoundError:
            continue
        T = float(tl["T"])
        rates = exit_rates(cur["awr"], T)
        cuts = [float(c) for c in tl.get("cuts", []) if c > 0]
        starts = [w["s"] for i, w in enumerate(words) if i == 0 or w["s"] - words[i - 1]["e"] > 0.25]
        for r in rates:
            pools["all"].append(r["exit_per_s"])
            if any(c <= r["t0"] < c + 1.5 for c in cuts):
                pools["cut"].append(r["exit_per_s"])
            if any(s <= r["t0"] < s + 1.5 for s in starts):
                pools["line_start"].append(r["exit_per_s"])
    base = st.mean(pools["all"]) if pools["all"] else 0
    for k, v in pools.items():
        if v:
            print(f"{k:11s} n={len(v):4d} mean exit {st.mean(v)*100:.2f}%/s ({st.mean(v)/base:.2f}x all)")
    print("Pooled across reels; read after ~30 curves. One reel is an anecdote.")


def main():
    p = argparse.ArgumentParser()
    sp = p.add_subparsers(dest="cmd", required=True)
    m = sp.add_parser("map"); m.add_argument("curve"); m.add_argument("--reel"); m.add_argument("--offset", type=float, default=0.25); m.add_argument("--top", type=int, default=5)
    sp.add_parser("events")
    a = p.parse_args()
    {"map": cmd_map, "events": cmd_events}[a.cmd](a)


if __name__ == "__main__":
    main()
