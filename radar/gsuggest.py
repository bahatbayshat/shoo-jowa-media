"""Google and YouTube autocomplete for the US (public, unofficial endpoint, no volumes: order only).

What people type is a direct demand signal: a product whose name completes from a short prefix, and whose
completions are shopping phrases ("best", "amazon", "review"), has buyers behind it. Cached on disk.
"""
import hashlib
import json
import os
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0"}
CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache", "suggest")
BUY_WORDS = ("best", "amazon", "review", "reviews", "for sale", "price", "cheap", "walmart", "target",
             "near me", "kit", "set", "gift", "dupe", " vs ", "worth it", "where to buy", "sale", "deal")

_last = [0.0]


def suggest(q, yt=False, gl="US", hl="en", cache_hours=20, gap=0.45, timeout=12):
    """Completions for a query, best first. [] when the endpoint does not answer."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    key = hashlib.sha1(("%s|%s|%s|%s" % (q, yt, gl, hl)).encode("utf-8")).hexdigest()
    path = os.path.join(CACHE_DIR, key + ".json")
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < cache_hours * 3600:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    p = {"client": "firefox", "hl": hl, "gl": gl, "ie": "utf-8", "oe": "utf-8", "q": q}
    if yt:
        p["ds"] = "yt"
    url = "https://suggestqueries.google.com/complete/search?" + urllib.parse.urlencode(p)
    wait = gap - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
            out = json.loads(r.read().decode("utf-8", "replace"))[1]
    except Exception:
        return []
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f)
    return out


def profile(term):
    """Autocomplete profile of one product term.

    web / youtube: the completions themselves.
    completes: True when typing the first ~60% of the term already offers the term (people finish this query a lot).
    buy_hits: completions that are shopping phrases.
    """
    term_l = term.lower().strip()
    web = suggest(term_l + " ")
    web_bare = suggest(term_l)
    yt = suggest(term_l + " ", yt=True)
    best = suggest("best " + term_l)
    cut = max(4, int(len(term_l) * 0.6))
    prefix = suggest(term_l[:cut])
    completes = any(s.lower().startswith(term_l) for s in prefix)
    seen, merged = set(), []
    for s in web + web_bare + best:
        s_l = s.lower()
        if s_l not in seen and s_l != term_l:
            seen.add(s_l)
            merged.append(s)
    buy = [s for s in merged if any(w in " " + s.lower() + " " for w in BUY_WORDS)]
    return {"web": merged[:14], "youtube": yt[:8], "completes": completes,
            "buy_hits": buy[:8], "n_web": len(merged), "n_youtube": len(yt)}


if __name__ == "__main__":
    import sys
    for t in sys.argv[1:] or ["bedside carafe"]:
        print(json.dumps({t: profile(t)}, indent=1))
