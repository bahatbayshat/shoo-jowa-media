#!/usr/bin/env python3
"""Audit of the weeks the radar leaves out.

Claim under test: in the weeks listed in radar.LEFT_OUT, Google's US index rises for unrelated products at the
same time, far more for rarely searched products than for popular ones, and the same weeks a year earlier show
no such rise. If the claim were false, the "this year" column would sit near 1.0 like the "year before" column.

  python3 audit.py          # reads the cache only, no network
"""
import hashlib
import json
import os

from radar import left_out, mean, median

HERE = os.path.dirname(os.path.abspath(__file__))


def cached(term):
    p = os.path.join(HERE, "cache", "trends",
                     hashlib.sha1(("series|US|today 5-y|" + term).encode("utf-8")).hexdigest() + ".json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


def table(seeds, title):
    rows = []
    for s in seeds:
        c = cached(s["term"])
        if not c:
            continue
        pairs = [(x, t) for x, p, t in zip(c["values"][s["term"]], c["partial"], c["times"]) if not p]
        v = [x for x, _ in pairs]
        out = [left_out(t) for _, t in pairs]
        n = len(v)
        inside = [i for i in range(n - 52, n) if out[i]]
        # the rest of the year, without the last six weeks (holiday season) so the baseline is an ordinary week
        outside = [i for i in range(n - 52, n - 6) if not out[i]]
        if not inside or not outside:
            continue
        this_year = mean(v[i] for i in inside) / max(mean(v[i] for i in outside), 0.5)
        year_before = mean(v[i - 52] for i in inside) / max(mean(v[i - 52] for i in outside), 0.5)
        rows.append((s["term"], this_year, year_before, median([v[i] for i in outside])))
    if not rows:
        print("\n%s: nothing measured yet" % title)
        return
    rows.sort(key=lambda r: -r[1])
    print("\n%s" % title)
    print("%-28s %12s %12s %14s" % ("product", "this year", "year before", "ordinary week"))
    for r in rows:
        print("%-28s %11.2fx %11.2fx %14.1f" % r)
    up = sum(1 for r in rows if r[1] >= 1.25)
    print("\nproducts measured: %d" % len(rows))
    print("left-out weeks against the rest of the year, median: this year %.2fx, year before %.2fx"
          % (median([r[1] for r in rows]), median([r[2] for r in rows])))
    print("products at least 25%% higher in those weeks this year: %d of %d" % (up, len(rows)))


def main():
    cfg = json.load(open(os.path.join(HERE, "seeds.json"), encoding="utf-8"))
    table(cfg["seeds"], "Products named by trend reports")
    table([{"term": c} for c in cfg.get("controls", [])], "Control products (named by no report)")


if __name__ == "__main__":
    main()
