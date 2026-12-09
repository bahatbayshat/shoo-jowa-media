#!/usr/bin/env python3
"""US demand radar: tests candidate products against live US Google data and ranks them.

  python3 radar.py                      # full run, writes out/radar-YYYY-MM-DD.json and .md
  python3 radar.py --only "bedside carafe,record player"
  python3 radar.py --rescore            # no network: re-rank from cached data

For each seed (a product named by a published trend source) the radar reads:
  1. Google Trends, United States, weekly, five years  -> growth against the same weeks last year,
     12-month growth, short momentum, and how dense the data is (thin data = little real demand).
  2. Google and YouTube autocomplete, United States     -> whether the name completes from a prefix
     and how many completions are shopping phrases.
It then scores 0-100:
  rising against last year 35 + in demand now 20 + steady demand 15 + buying intent 15 + payout 10 + fresh source 5.
Weeks listed in LEFT_OUT are excluded from every comparison (a fault in the source data, see audit.py).
Seeds with thin US data go to a watchlist instead of the ranking. Standard library only.
"""
import argparse
import datetime as dt
import json
import math
import os
import sys

from gsuggest import profile
from gtrends import Trends, TrendsError

HERE = os.path.dirname(os.path.abspath(__file__))
TICKET_USD = {"low": 15, "mid": 45, "high": 130, "premium": 400}
TAG = "teiglcc-20"


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0


def clip(x, lo, hi):
    return max(lo, min(hi, x))


# Weeks left out of every comparison. In this stretch Google's index rises in the same weeks for unrelated
# products, by a small amount for popular ones and many times over for rarely searched ones. Demand does not
# move like that, so the radar treats these weeks as a measurement fault (see `python3 audit.py`).
LEFT_OUT = [("2026-03-15", "2026-07-05")]          # week start dates, inclusive


def left_out(epoch):
    d = dt.datetime.fromtimestamp(epoch, dt.timezone.utc).date().isoformat()
    return any(a <= d <= b for a, b in LEFT_OUT)


def median(xs):
    xs = sorted(xs)
    n = len(xs)
    if not n:
        return 0.0
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2.0


def weekly_metrics(values, partial, times):
    """Growth, season and steadiness from a five-year weekly series (index 0-100), with faulty weeks left out."""
    rows = [(x, t) for x, p, t in zip(values, partial, times) if not p]
    v = [x for x, _ in rows]
    out = [left_out(t) for _, t in rows]
    n = len(v)
    if n < 110:
        return None

    def pair(first, last):
        """Mean of weeks first..last (negative indexes from the end) against the same weeks a year earlier,
        using only pairs where both weeks count."""
        idx = [i for i in range(n + first, n + last + 1) if not out[i] and not out[i - 52]]
        if not idx:
            return 0.0, 0.0
        return mean(v[i] for i in idx), mean(v[i - 52] for i in idx)

    recent, year_ago = pair(-4, -1)
    recent12, year_ago12 = pair(-12, -1)
    year_now, year_then = pair(-52, -1)
    counted = [v[i] for i in range(n - 52, n) if not out[i]]
    usual = median(counted)
    density = sum(1 for x in counted if x > 0) / float(len(counted))
    clean_top = max([v[i] for i in range(n - 104, n) if not out[i]] or [0])
    return {
        "recent": round(recent, 1),
        "year_ago": round(year_ago, 1),
        "yoy": round(recent / max(year_ago, 1.0), 2),             # last 4 weeks vs the same 4 weeks a year earlier
        "yoy12": round(recent12 / max(year_ago12, 1.0), 2),       # last 12 weeks vs the same 12 a year earlier
        "annual": round(year_now / max(year_then, 1.0), 2),       # every counted week of the year vs the same weeks a year earlier
        "usual": round(usual, 1),                                 # this product's ordinary week (median of the counted weeks)
        "heat": round(recent / max(usual, 1.0), 2),               # now vs its ordinary week
        "density": round(density, 2),
        "counted": len(counted),
        "active": sum(1 for x in counted if x > 0),
        "clean_top": clean_top,
        "series": v[-104:],
        "left_out": [i for i in range(104) if out[n - 104 + i]],  # positions in `series` that do not count
    }


def is_thin(m):
    """Too little clean US data to rank: rare searches, almost nothing now, or a scale too coarse to read."""
    coarse = m["clean_top"] < 30 and m["usual"] < 6
    return m["density"] < 0.5 or m["recent"] < 3 or coarse


def norm_log2(ratio, cap):
    return clip(math.log2(max(ratio, 0.01)), 0, cap) / cap


def score(seed, m, prof, sources, today):
    reliability = clip(m["density"] / 0.85, 0.5, 1.0)            # patchy data earns less trust
    # Rising: the season-proof comparisons. Each sets this year against the same weeks of last year.
    raw = 0.45 * norm_log2(m["yoy12"], 2.5) + 0.25 * norm_log2(m["yoy"], 2.5) + 0.30 * norm_log2(m["annual"], 2)
    now_factor = clip(m["heat"], 0.5, 1.0)                        # well below its ordinary week = off season
    rising = 35 * raw * reliability * now_factor
    # In demand now: how far this week runs above the product's own ordinary week (4x or more = full marks).
    season = 20 * norm_log2(m["heat"], 2) * reliability
    steady = 15 * (0.7 * m["density"] + 0.3 * (1.0 if prof["completes"] else 0.0))
    intent = 9 * min(len(prof["buy_hits"]), 6) / 6 + 6 * min(prof["n_web"], 12) / 12
    usd = seed["rate"] / 100.0 * TICKET_USD[seed["ticket"]]
    payout = 10 * clip(math.log10(max(usd, 0.01) / 0.3) / math.log10(60), 0, 1)
    published = dt.date.fromisoformat(sources[seed["source"]]["published"])
    age = (today - published).days
    fresh = 5 if age <= 14 else 3 if age <= 60 else 0
    parts = {"rising": round(rising, 1), "season": round(season, 1), "steady": round(steady, 1),
             "intent": round(intent, 1), "payout": round(payout, 1), "fresh": fresh}
    return round(sum(parts.values()), 1), parts, round(usd, 2)


def amazon_link(query):
    return "https://www.amazon.com/s?k=" + "+".join(query.split()) + "&tag=" + TAG


def run(args):
    with open(os.path.join(HERE, "seeds.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    seeds, sources = cfg["seeds"], cfg["sources"]
    if args.only:
        wanted = {s.strip().lower() for s in args.only.split(",")}
        seeds = [s for s in seeds if s["term"].lower() in wanted]
    today = dt.date.today()
    trends = Trends(geo="US", min_gap=args.gap, max_gap=args.gap + 3, verbose=True,
                    cache_hours=10 ** 6 if args.rescore else 20)
    ranked, watch, failed = [], [], []
    for i, seed in enumerate(seeds, 1):
        term = seed["term"]
        try:
            if args.rescore:
                hit = trends._cached("series|US|today 5-y|" + term)
                if hit is None:
                    failed.append({"term": term, "error": "no cached data"})
                    continue
                s = hit
            else:
                s = trends.series(term, "today 5-y")
        except TrendsError as e:
            print("[%2d/%d] %-28s FAILED %s" % (i, len(seeds), term, e), flush=True)
            failed.append({"term": term, "error": str(e)})
            continue
        m = weekly_metrics(s["values"][term], s["partial"], s["times"])
        if m is None:
            failed.append({"term": term, "error": "series too short"})
            continue
        prof = profile(term)
        total, parts, usd = score(seed, m, prof, sources, today)
        row = dict(seed)
        row.update({"score": total, "parts": parts, "commission_usd_est": usd, "metrics": m,
                    "suggest": prof, "source_name": sources[seed["source"]]["name"],
                    "source_url": sources[seed["source"]]["url"],
                    "source_published": sources[seed["source"]]["published"],
                    "source_when": ("in " + sources[seed["source"]]["published_label"])
                    if sources[seed["source"]].get("published_label") else "",
                    "amazon_url": amazon_link(seed.get("query", term))})
        thin = is_thin(m)
        (watch if thin else ranked).append(row)
        print("[%2d/%d] %-28s score %5.1f  yoy4 x%.2f  yoy12 x%.2f  year x%.2f  heat %.2f  density %.2f%s"
              % (i, len(seeds), term, total, m["yoy"], m["yoy12"], m["annual"], m["heat"], m["density"],
                 "  (thin)" if thin else ""), flush=True)
        # write progress after every seed so a stopped run keeps its work
        dump(args, today, ranked, watch, failed, sources, trends, partial_run=True)
    # control products (never ranked): only their series, for the audit of the left-out weeks
    controls = []
    for term in cfg.get("controls", []):
        hit = trends._cached("series|US|today 5-y|" + term)
        if hit is None:
            continue
        m = weekly_metrics(hit["values"][term], hit["partial"], hit["times"])
        if m:
            controls.append({"term": term, "metrics": m})
    dump(args, today, ranked, watch, failed, sources, trends, partial_run=False, controls=controls)


def dump(args, today, ranked, watch, failed, sources, trends, partial_run, controls=()):
    ranked = sorted(ranked, key=lambda r: -r["score"])
    watch = sorted(watch, key=lambda r: -r["score"])
    out_dir = os.path.join(HERE, "out")
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, "radar-%s" % today.isoformat())
    data = {"edition": today.isoformat(), "geo": "US", "complete": not partial_run,
            "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
            "sources": sources, "ranked": ranked, "watchlist": watch, "failed": failed,
            "controls": list(controls), "trends_calls": trends.calls}
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    if partial_run:
        return
    lines = ["# US demand radar, edition %s" % today.isoformat(), "",
             "| # | product | score | last 12 wks vs last year | last 4 wks vs last year | counted year vs last year | now vs ordinary week | density | est. commission/sale | source |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(ranked, 1):
        m = r["metrics"]
        lines.append("| %d | %s | %.1f | x%.2f | x%.2f | x%.2f | %.2f | %.2f | $%.2f | %s: %s |" % (
            i, r["term"], r["score"], m["yoy12"], m["yoy"], m["annual"], m["heat"], m["density"],
            r["commission_usd_est"], r["source_name"], r["signal"]))
    lines += ["", "Watchlist (thin US data): " + ", ".join(r["term"] for r in watch),
              "Failed: " + ", ".join(r["term"] for r in failed)]
    with open(base + ".md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\nranked %d, watchlist %d, failed %d, trends calls %d -> %s.json"
          % (len(ranked), len(watch), len(failed), trends.calls, base), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--gap", type=float, default=7.0, help="seconds between Google Trends calls")
    ap.add_argument("--rescore", action="store_true")
    run(ap.parse_args())
