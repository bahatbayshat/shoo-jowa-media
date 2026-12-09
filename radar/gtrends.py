"""Google Trends reader (US by default): interest over time and related queries.

Uses the public endpoints behind trends.google.com (unofficial, no key). Every answer is cached on disk, calls are
spaced out, and a 429 backs off, so a full radar run stays polite. Standard library only.
"""
import hashlib
import http.cookiejar
import json
import os
import random
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://trends.google.com/trends"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/120.0 Safari/537.36")
CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache", "trends")


class TrendsError(Exception):
    pass


class Trends:
    def __init__(self, geo="US", min_gap=1.6, max_gap=3.0, cache_hours=20, verbose=False):
        self.geo = geo
        self.min_gap, self.max_gap = min_gap, max_gap
        self.cache_seconds = cache_hours * 3600
        self.verbose = verbose
        self.calls = 0
        self.cache_hits = 0
        self._last = 0.0
        jar = http.cookiejar.CookieJar()
        self._op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        self._op.addheaders = [("User-Agent", UA), ("Accept-Language", "en-US,en;q=0.9")]
        self._warm = False
        self.tries = 5                      # attempts per request; a patient caller can set 1 and do its own waiting
        os.makedirs(CACHE_DIR, exist_ok=True)

    # ---- plumbing -------------------------------------------------------
    def _cache_path(self, key):
        return os.path.join(CACHE_DIR, hashlib.sha1(key.encode("utf-8")).hexdigest() + ".json")

    def _cached(self, key):
        p = self._cache_path(key)
        if not os.path.exists(p):
            return None
        with open(p, encoding="utf-8") as f:
            hit = json.load(f)
        # age comes from the time stored in the file (a git checkout resets file times), else from the file time
        fetched = hit.get("_fetched") if isinstance(hit, dict) else None
        if time.time() - (fetched or os.path.getmtime(p)) < self.cache_seconds:
            self.cache_hits += 1
            return hit
        return None

    def _store(self, key, value):
        if isinstance(value, dict):
            value["_fetched"] = int(time.time())
        with open(self._cache_path(key), "w", encoding="utf-8") as f:
            json.dump(value, f)

    def _get(self, url, tries=None):
        tries = tries or self.tries
        if not self._warm:
            try:
                self._op.open(BASE + "/?geo=" + self.geo, timeout=25).read(256)
            except Exception:
                pass
            self._warm = True
        wait = 20.0
        for attempt in range(tries):
            gap = random.uniform(self.min_gap, self.max_gap) - (time.time() - self._last)
            if gap > 0:
                time.sleep(gap)
            self._last = time.time()
            self.calls += 1
            try:
                with self._op.open(url, timeout=30) as r:
                    body = r.read().decode("utf-8", "replace")
                return json.loads(body[body.index("{"):])
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503) and attempt < tries - 1:
                    if self.verbose:
                        print("  trends HTTP %s, waiting %.0fs" % (e.code, wait), flush=True)
                    time.sleep(wait)
                    wait = min(wait * 2, 180)
                    self._warm = False
                    continue
                raise TrendsError("HTTP %s" % e.code)
            except (urllib.error.URLError, ValueError, TimeoutError) as e:
                if attempt < tries - 1:
                    time.sleep(5)
                    continue
                raise TrendsError(repr(e)[:120])

    def _widgets(self, keywords, timeframe):
        req = {"comparisonItem": [{"keyword": k, "geo": self.geo, "time": timeframe} for k in keywords],
               "category": 0, "property": ""}
        url = BASE + "/api/explore?" + urllib.parse.urlencode(
            {"hl": "en-US", "tz": "0", "req": json.dumps(req, separators=(",", ":"))})
        return self._get(url).get("widgets", [])

    # ---- public ---------------------------------------------------------
    def series(self, keywords, timeframe="today 5-y"):
        """Interest over time for 1-5 keywords in one comparison.

        Returns {"times": [epoch...], "values": {keyword: [0-100...]}, "partial": [bool...]}.
        Values are scaled to the highest point among the keywords in the request.
        """
        if isinstance(keywords, str):
            keywords = [keywords]
        key = "series|%s|%s|%s" % (self.geo, timeframe, "|".join(keywords))
        hit = self._cached(key)
        if hit is not None:
            return hit
        widget = next((w for w in self._widgets(keywords, timeframe) if w.get("id") == "TIMESERIES"), None)
        if widget is None:
            raise TrendsError("no timeseries widget")
        url = BASE + "/api/widgetdata/multiline?" + urllib.parse.urlencode(
            {"hl": "en-US", "tz": "0", "req": json.dumps(widget["request"], separators=(",", ":")),
             "token": widget["token"]})
        rows = self._get(url).get("default", {}).get("timelineData", [])
        out = {"times": [int(r["time"]) for r in rows],
               "values": {k: [r["value"][i] for r in rows] for i, k in enumerate(keywords)},
               "partial": [bool(r.get("isPartial")) for r in rows]}
        self._store(key, out)
        return out

    def related(self, keyword, timeframe="today 3-m"):
        """Related queries for one keyword: {"top": [(query, value)], "rising": [(query, growth)]}."""
        key = "related|%s|%s|%s" % (self.geo, timeframe, keyword)
        hit = self._cached(key)
        if hit is not None:
            return hit
        widget = next((w for w in self._widgets([keyword], timeframe) if w.get("id") == "RELATED_QUERIES"), None)
        if widget is None:
            raise TrendsError("no related-queries widget")
        url = BASE + "/api/widgetdata/relatedsearches?" + urllib.parse.urlencode(
            {"hl": "en-US", "tz": "0", "req": json.dumps(widget["request"], separators=(",", ":")),
             "token": widget["token"]})
        lists = self._get(url).get("default", {}).get("rankedList", [])
        def rows(i):
            if len(lists) <= i:
                return []
            return [(r.get("query"), r.get("formattedValue") or r.get("value")) for r in lists[i].get("rankedKeyword", [])]
        out = {"top": rows(0), "rising": rows(1)}
        self._store(key, out)
        return out


if __name__ == "__main__":
    import sys
    t = Trends(verbose=True)
    for kw in sys.argv[1:] or ["record player"]:
        s = t.series(kw)
        v = s["values"][kw]
        print(kw, "weeks:", len(v), "last 8:", v[-8:], "max:", max(v) if v else None)
    print("calls", t.calls, "cache hits", t.cache_hits)
