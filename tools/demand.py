"""Arabic question demand from Google and YouTube autocomplete (free, no key, unofficial endpoint).

What people type is the closest free signal of what Arabic speakers want explained. The endpoint returns the
order of completions only (no volumes), so a question is ranked by how many lists it appears in (stems x
countries x web/YouTube) and how high. Use it to find and to check topics; trends.py sizes a term over time.

  python3 demand.py suggest "هل اغلاق التطبيقات"          # raw completions: web and YouTube, JO / SA / EG
  python3 demand.py scan                                   # question stems x device nouns: ranked candidates
  python3 demand.py scan --nouns "الشاحن,الراوتر" --json out.json
  python3 demand.py score "لماذا يسخن الهاتف عند الشحن"     # demand points 0-20 for one question

Findings of 9 Dec 2026 (live tests): the stem's dialect changes the results (لماذا / ليش / ليه), the country
parameter barely does; YouTube completions lean to "how it works" questions. Keep calls modest: the endpoint
is undocumented and may throttle.
"""
import argparse, json, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

GEOS = ["JO", "SA", "EG"]
WHY = ["لماذا", "ليش", "ليه"]                      # the same question in standard, Levantine/Gulf and Egyptian Arabic
STEMS = WHY + ["هل", "كيف"]
NOUNS = ["الهاتف", "الجوال", "الايفون", "الشاحن", "البطارية", "الشاشة", "الواي فاي", "السماعة"]
UA = {"User-Agent": "Mozilla/5.0"}


def suggest(q, gl="JO", yt=False, timeout=15):
    """Completions for a query, best first. [] when the endpoint does not answer."""
    p = {"client": "firefox", "hl": "ar", "gl": gl, "ie": "utf-8", "oe": "utf-8", "q": q}
    if yt:
        p["ds"] = "yt"
    url = "https://suggestqueries.google.com/complete/search?" + urllib.parse.urlencode(p)
    for _ in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))[1]
        except Exception:
            time.sleep(1.0)
    return []


def norm(s):
    """Fold spelling variants so one question found in two lists counts once."""
    s = re.sub("[ً-ْـ]", "", s)
    s = re.sub("[إأآ]", "ا", s).replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", s).strip()


def scan(nouns=NOUNS, stems=STEMS, geos=("JO", "SA"), workers=4):
    """Ranked questions: every stem with every noun, on the web for each country and on YouTube for the first."""
    jobs = [(st, n, g, False) for st in stems for n in nouns for g in geos] + [(st, n, geos[0], True) for st in stems for n in nouns]
    hits = {}

    def run(j):
        return j, suggest(f"{j[0]} {j[1]}", j[2], j[3])

    with ThreadPoolExecutor(workers) as ex:
        for (st, n, g, yt), res in ex.map(run, jobs):
            for rank, s in enumerate(res):
                h = hits.setdefault(norm(s), {"q": s, "lists": 0, "geos": set(), "yt": False, "stems": set(), "best": 99})
                h["lists"] += 1; h["geos"].add(g); h["stems"].add(st); h["best"] = min(h["best"], rank)
                h["yt"] = h["yt"] or yt
    rows = sorted(hits.values(), key=lambda h: (-h["lists"], -int(h["yt"]), h["best"]))
    for h in rows:
        h["geos"], h["stems"] = sorted(h["geos"]), sorted(h["stems"])
    return rows


def score(question, gl="JO"):
    """Demand points for one question, as in CLAUDE.md "Trend sources": 5 for each question stem (the three "why"
    dialect stems, هل, كيف) whose completions contain the question's content words (max 15), plus 5 when
    YouTube completes it too."""
    words = [w for w in norm(question).replace("؟", "").split() if w not in map(norm, STEMS)]
    core, seed = set(words), " ".join(words[:2])

    def found(lst):
        return any(len(core & set(norm(s).split())) >= max(2, round(0.6 * len(core))) for s in lst)

    stems = [st for st in STEMS if found(suggest(f"{st} {seed}", gl))]
    yt = found(suggest(f"{norm(question).split()[0]} {seed}", gl, yt=True)) or found(suggest(seed, gl, yt=True))
    return {"question": question, "points": min(15, 5 * len(stems)) + (5 if yt else 0), "stems": stems, "youtube": yt}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("suggest"); a.add_argument("q")
    b = sub.add_parser("scan"); b.add_argument("--nouns"); b.add_argument("--json"); b.add_argument("--top", type=int, default=40)
    c = sub.add_parser("score"); c.add_argument("q")
    args = ap.parse_args()
    if args.cmd == "suggest":
        for g in GEOS:
            print(f"web {g}:", " | ".join(suggest(args.q, g)))
        print("youtube:", " | ".join(suggest(args.q, "JO", yt=True)))
    elif args.cmd == "scan":
        rows = scan([n.strip() for n in args.nouns.split(",")] if args.nouns else NOUNS)
        for h in rows[:args.top]:
            print(f'{h["lists"]:>2} lists  {"YT " if h["yt"] else "   "}{",".join(h["geos"])}  {h["q"]}')
        if args.json:
            json.dump(rows, open(args.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    else:
        print(json.dumps(score(args.q), ensure_ascii=False))
