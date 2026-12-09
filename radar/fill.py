#!/usr/bin/env python3
"""Patient filler: fetches the seeds that have no cached Google Trends series yet.

Google rate-limits this endpoint per address. When it refuses, this waits a long time and asks once more,
instead of hammering. One seed costs two requests. Results land in the same cache radar.py reads, so
`python3 radar.py --rescore` afterwards ranks everything measured so far.

  python3 fill.py [--wait 360] [--gap 14] [--max-minutes 120] [--max-age-hours 100]
"""
import argparse
import json
import os
import time

from gtrends import Trends, TrendsError

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wait", type=float, default=360, help="seconds to wait after a refusal")
    ap.add_argument("--gap", type=float, default=14, help="seconds between successful seeds")
    ap.add_argument("--max-minutes", type=float, default=120)
    ap.add_argument("--max-age-hours", type=float, default=10 ** 6,
                    help="treat cached series older than this as missing (use about 100 for a new weekly edition)")
    a = ap.parse_args()
    cfg = json.load(open(os.path.join(HERE, "seeds.json"), encoding="utf-8"))
    seeds = cfg["seeds"] + [{"term": c} for c in cfg.get("controls", [])]      # controls last
    t = Trends(geo="US", min_gap=4, max_gap=6, cache_hours=a.max_age_hours, verbose=False)
    t.tries = 1
    todo = [s["term"] for s in seeds if t._cached("series|US|today 5-y|" + s["term"]) is None]
    print(time.strftime("%H:%M:%S"), "missing:", len(todo), flush=True)
    deadline = time.time() + a.max_minutes * 60
    refusals = 0
    while todo and time.time() < deadline:
        term = todo[0]
        try:
            s = t.series(term, "today 5-y")
            print(time.strftime("%H:%M:%S"), "ok  ", term, "weeks", len(s["values"][term]), "left", len(todo) - 1, flush=True)
            todo.pop(0)
            refusals = 0
            time.sleep(a.gap)
        except TrendsError as e:
            refusals += 1
            t._warm = False
            print(time.strftime("%H:%M:%S"), "wait", term, str(e), "refusal", refusals, flush=True)
            time.sleep(a.wait)
    print(time.strftime("%H:%M:%S"), "done, still missing:", len(todo), ",".join(todo), flush=True)


if __name__ == "__main__":
    main()
