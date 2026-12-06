#!/usr/bin/env python3
"""JUWWA news radar: finds breaking tech and AI events worth a same-day explainer reel.

Standard library only.
  python3 radar.py [--json out.json] [--window 36] [--interval 65] [--backtest DAYS]

Signals
  official  first-party newsrooms, weight 3 (OpenAI, Anthropic, Google AI, DeepMind, Apple,
            Microsoft, NVIDIA, Meta, Samsung)
  press     TechCrunch AI and The Verge AI, weight 1.5
  hn        Hacker News stories with 80+ points, weight 1 + points/300 (capped at 4)
  youtube   breakout videos of top tech creators: views per hour >= 3x the channel median,
            weight 1 + ratio/3 (capped at 3)
Items are clustered into events by title similarity plus shared watched names.
Score = sum over distinct sources of each source's best weight, x1.4 when a launch word
appears, x1.3 when a consumer product appears.
Breaking = score >= 8 with an official source or 3+ sources.
crossed_at = the time the running score first reached 8.
new_breaking = breaking events whose crossed_at falls inside the last --interval minutes, so
an hourly run alerts once per event without keeping any state.
"""
import argparse
import datetime as dt
import email.utils
import json
import os
import re
import statistics
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (JUWWA news radar)"}
NOW = dt.datetime.now(dt.timezone.utc)
THRESHOLD = 8.0
RAW = "https://raw.githubusercontent.com/bahatbayshat/shoo-jowa-media/main/tools/radar_state/anthropic_news.txt"

OFFICIAL = {
    "OpenAI": "https://openai.com/news/rss.xml",
    "Google AI": "https://blog.google/technology/ai/rss/",
    "DeepMind": "https://deepmind.google/blog/rss.xml",
    "Apple": "https://www.apple.com/newsroom/rss-feed.rss",
    "Microsoft": "https://blogs.microsoft.com/feed/",
    "NVIDIA": "https://nvidianews.nvidia.com/releases.xml",
    "Meta": "https://about.fb.com/news/feed/",
    "Samsung": "https://news.samsung.com/global/feed",
}
PRESS = {
    "TechCrunch": "https://techcrunch.com/category/artificial-intelligence/feed/",
    "The Verge": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
}
YOUTUBE = {  # top tech and AI creators; channel ids verified 2026-12-06
    "MKBHD": "UCBJycsmduvYEL83R_U4JriQ", "Linus Tech Tips": "UCXuqSBlHAE6Xw-yeJA0Tunw",
    "Mrwhosetheboss": "UCMiJRAwDNSNzuYeN2uWa0pA", "Fireship": "UCsBjURrPoezykLs9EqgamOA",
    "Two Minute Papers": "UCbfYPyITQ-7l4upoX8nvctg", "AI Explained": "UCNJ1Ymd5yFuUPtn21xtRbbw",
    "Matt Wolfe": "UChpleBmo18P08aKCIgti38g", "The Verge": "UCddiUEpeqJcYeBxX1IVBKvQ",
    "OpenAI": "UCXZCJLdBC09xxGZ6gcdrc6A", "Google DeepMind": "UCP7jMXSY2xbc3KCAE0MHQ-A",
}
WATCH = {  # watched names: shared names pull items into one event
    "openai": r"open ?ai", "chatgpt": r"chatgpt", "gpt": r"\bgpt[- ]?\d", "sora": r"\bsora\b",
    "codex": r"\bcodex\b", "anthropic": r"anthropic", "claude": r"\bclaude\b", "google": r"\bgoogle\b",
    "gemini": r"\bgemini\b", "deepmind": r"deepmind", "apple": r"\bapple\b", "iphone": r"\biphone",
    "ios": r"\bios ?\d*\b", "siri": r"\bsiri\b", "meta": r"\bmeta\b", "llama": r"\bllama\b",
    "whatsapp": r"whatsapp", "instagram": r"instagram", "microsoft": r"microsoft", "copilot": r"copilot",
    "windows": r"\bwindows\b", "nvidia": r"nvidia", "samsung": r"samsung", "galaxy": r"\bgalaxy\b",
    "xai": r"\bxai\b", "grok": r"\bgrok\b", "deepseek": r"deepseek", "mistral": r"mistral",
    "qwen": r"\bqwen\b", "tesla": r"\btesla\b", "android": r"android", "pixel": r"\bpixel\b",
    "crypto": r"cryptograph|encryption", "quantum": r"quantum", "chip": r"\bchips?\b|\bgpu",
}
CONSUMER = {"chatgpt", "claude", "gemini", "iphone", "ios", "siri", "whatsapp", "instagram", "copilot",
            "windows", "galaxy", "android", "pixel", "sora", "gpt", "crypto"}
LAUNCH = re.compile(r"introduc|launch|unveil|announc|available|releas|rolling out|now in|debut|"
                    r"joint statement|breakthrough|new model|meet ", re.I)
STOP = set("the a an and or of to in on for with from by at as is are be this that it its how why what "
           "new now your you our we they into over about after more most just can will has have was "
           "were not but than then".split())


try:  # Google Trends demand signal (tools/trends.py); fetched next to radar.py when run standalone
    import importlib.util, os as _os, sys as _sys, urllib.request as _u
    _here = _os.path.dirname(_os.path.abspath(__file__))
    _tp = _os.path.join(_here, "trends.py")
    if not _os.path.exists(_tp):
        _tp = "/tmp/juwwa_trends.py"
        open(_tp, "wb").write(_u.urlopen("https://raw.githubusercontent.com/bahatbayshat/shoo-jowa-media/main/tools/trends.py", timeout=20).read())
    _spec = importlib.util.spec_from_file_location("trends", _tp); trends = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(trends)
except Exception:
    trends = None


def fetch(url, timeout=25):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def when(text):
    text = (text or "").strip()
    if not text:
        return None
    try:
        t = email.utils.parsedate_to_datetime(text)
    except (TypeError, ValueError):
        try:
            t = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def unescape(s):
    s = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", s or "", flags=re.S)
    for a, b in (("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#39;", "'"), ("&#8217;", "'")):
        s = s.replace(a, b)
    return re.sub(r"<[^>]+>", "", s).strip()


def parse_feed(xml):
    out = []
    for block in re.findall(r"<item\b.*?</item>|<entry\b.*?</entry>", xml, re.S):
        title = unescape((re.search(r"<title[^>]*>(.*?)</title>", block, re.S) or [None, ""])[1])
        link = re.search(r"<link>(.*?)</link>", block, re.S)
        link = unescape(link.group(1)) if link else (re.search(r'<link[^>]*href="([^"]+)"', block) or [None, ""])[1]
        date = re.search(r"<pubDate>(.*?)</pubDate>|<published>(.*?)</published>|<updated>(.*?)</updated>", block, re.S)
        t = when(next((g for g in date.groups() if g), "")) if date else None
        if title and t:
            out.append({"title": title, "url": link, "time": t})
    return out


def src_official(name, url):
    return [dict(it, source=name, kind="official", weight=3.0) for it in parse_feed(fetch(url))]


def src_press(name, url):
    return [dict(it, source=name, kind="press", weight=1.5) for it in parse_feed(fetch(url))]


def src_anthropic(hours):
    """New /news/ pages: in the sitemap, not in the committed baseline, changed within the window."""
    try:
        here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "radar_state", "anthropic_news.txt")
        base = open(here).read() if os.path.exists(here) else fetch(RAW)
    except Exception:
        base = ""
    known = set(base.split())
    sm = fetch("https://www.anthropic.com/sitemap.xml")
    out = []
    for url, mod in re.findall(r"<loc>(https://www\.anthropic\.com/news/[^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", sm):
        slug, t = url.rsplit("/", 1)[-1], when(mod)
        if slug in known or not t or (NOW - t).total_seconds() > hours * 3600:
            continue
        try:
            title = unescape(re.search(r"<title>(.*?)</title>", fetch(url), re.S).group(1)).split("\\")[0]
        except Exception:
            title = slug.replace("-", " ")
        out.append({"title": title, "url": url, "time": t, "source": "Anthropic", "kind": "official", "weight": 3.0})
    return out


def src_hn(hours):
    q = urllib.parse.urlencode({"tags": "story", "hitsPerPage": 300,
                                "numericFilters": f"created_at_i>{int(NOW.timestamp()) - hours * 3600},points>80"})
    hits = json.loads(fetch(f"https://hn.algolia.com/api/v1/search_by_date?{q}"))["hits"]
    return [{"title": h["title"], "url": h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}",
             "time": dt.datetime.fromtimestamp(h["created_at_i"], dt.timezone.utc), "source": "Hacker News",
             "kind": "hn", "weight": 1 + min(h["points"] / 300, 3), "points": h["points"]} for h in hits]


def src_youtube(name, cid):
    xml = fetch(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
    vids = []
    for e in re.findall(r"<entry>.*?</entry>", xml, re.S):
        t = when(re.search(r"<published>(.*?)</published>", e).group(1))
        v = re.search(r'views="(\d+)"', e)
        link = re.search(r'<link rel="alternate" href="([^"]+)"', e)
        title = unescape(re.search(r"<title>(.*?)</title>", e, re.S).group(1))
        if t and v:
            age = max((NOW - t).total_seconds() / 3600, 1)
            vids.append({"title": title, "url": link.group(1) if link else "", "time": t, "age": age,
                         "vph": int(v.group(1)) / age, "views": int(v.group(1))})
    ref = [x["vph"] for x in vids if 48 <= x["age"] <= 720]
    med = statistics.median(ref) if ref else None
    out = []
    for x in vids:
        if med and x["age"] < 48 and x["vph"] >= 3 * med:
            ratio = x["vph"] / med
            out.append({"title": x["title"], "url": x["url"], "time": x["time"], "source": f"YouTube {name}",
                        "kind": "youtube", "weight": 1 + min(ratio / 3, 2), "ratio": round(ratio, 1),
                        "views": x["views"]})
    return out


def names(title):
    low = title.lower()
    return {k for k, rx in WATCH.items() if re.search(rx, low)}


def words(title):
    return {w for w in re.findall(r"[a-z0-9]+", title.lower()) if len(w) > 2 and w not in STOP}


def cluster(items):
    events = []
    for it in sorted(items, key=lambda x: x["time"]):
        it["names"], it["words"] = names(it["title"]), words(it["title"])
        best, best_sim = None, 0.0
        for ev in events:
            if abs((it["time"] - ev["items"][-1]["time"]).total_seconds()) > 48 * 3600:
                continue
            jac = len(it["words"] & ev["words"]) / max(len(it["words"] | ev["words"]), 1)
            sim = jac + 0.25 * len(it["names"] & ev["names"])
            if sim > best_sim:
                best, best_sim = ev, sim
        if best and best_sim >= 0.45:
            best["items"].append(it)
            best["words"] |= it["words"]
            best["names"] |= it["names"]
        else:
            events.append({"items": [it], "words": set(it["words"]), "names": set(it["names"])})
    return events


def score_events(events):
    out = []
    for ev in events:
        per_src, crossed, running = {}, None, 0.0
        launch = consumer = False
        for it in ev["items"]:  # time order
            launch |= bool(LAUNCH.search(it["title"]))
            consumer |= bool(it["names"] & CONSUMER)
            per_src[it["source"]] = max(per_src.get(it["source"], 0), it["weight"])
            running = sum(per_src.values()) * (1.4 if launch else 1) * (1.3 if consumer else 1)
            kinds = {x["kind"] for x in ev["items"] if x["time"] <= it["time"]}
            enough = "official" in kinds or len(per_src) >= 3
            if crossed is None and running >= THRESHOLD and enough:
                crossed = it["time"]
        lead = max(ev["items"], key=lambda x: (x["kind"] == "official", x["weight"]))
        out.append({
            "title": lead["title"], "score": round(running, 1), "breaking": crossed is not None,
            "crossed_at": crossed.isoformat() if crossed else None,
            "first_seen": ev["items"][0]["time"].isoformat(), "names": sorted(ev["names"]),
            "sources": sorted(per_src), "hn_points": max([x.get("points", 0) for x in ev["items"]]),
            "links": [{"source": x["source"], "title": x["title"], "url": x["url"]}
                      for x in sorted(ev["items"], key=lambda x: -x["weight"])[:6]],
        })
    return sorted(out, key=lambda e: -e["score"])


def gather(hours):
    jobs = [(src_official, n, u) for n, u in OFFICIAL.items()] + [(src_press, n, u) for n, u in PRESS.items()]
    jobs += [(src_youtube, n, c) for n, c in YOUTUBE.items()]
    items, errors = [], []
    with ThreadPoolExecutor(8) as pool:
        futs = {pool.submit(f, n, u): n for f, n, u in jobs}
        futs[pool.submit(src_hn, hours)] = "Hacker News"
        futs[pool.submit(src_anthropic, hours)] = "Anthropic"
        if trends is not None:
            futs[pool.submit(trends.src_trends, hours)] = "Google Trends"
        for f, n in futs.items():
            try:
                items += f.result()
            except Exception as e:
                errors.append(f"{n}: {str(e)[:80]}")
    cutoff = NOW - dt.timedelta(hours=hours)
    return [i for i in items if cutoff <= i["time"] <= NOW + dt.timedelta(hours=1)], errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    ap.add_argument("--window", type=int, default=36, help="hours an event stays fresh")
    ap.add_argument("--interval", type=int, default=65, help="minutes since the previous run")
    ap.add_argument("--schedule", default="", help="Amman run hours, e.g. 0,1,4,7,10,13,16-23: the "
                    "interval becomes the time since the previous scheduled hour plus 10 minutes")
    ap.add_argument("--backtest", type=int, default=0, help="days to replay")
    a = ap.parse_args()
    if a.schedule:
        hrs = set()
        for part in a.schedule.split(","):
            lo, _, hi = part.partition("-")
            hrs.update(range(int(lo), int(hi or lo) + 1))
        try:
            from zoneinfo import ZoneInfo
            local = NOW.astimezone(ZoneInfo("Asia/Amman"))
        except Exception:
            local = NOW.astimezone(dt.timezone(dt.timedelta(hours=3)))
        gap = next(g for g in range(1, 25) if (local.hour - g) % 24 in hrs)
        a.interval = gap * 60 + local.minute + 10
    hours = max(a.window, a.backtest * 24 + 48)
    items, errors = gather(hours)
    events = score_events(cluster(items))
    fresh = [e for e in events if dt.datetime.fromisoformat(e["first_seen"]) >= NOW - dt.timedelta(hours=a.window)]
    since = NOW - dt.timedelta(minutes=a.interval)
    new = [e for e in fresh if e["crossed_at"] and dt.datetime.fromisoformat(e["crossed_at"]) >= since]
    trends = sorted([i for i in items if i["kind"] == "youtube"], key=lambda i: -i["ratio"])[:8]
    report = {"generated": NOW.isoformat(timespec="minutes"), "window_h": a.window, "items": len(items),
              "errors": errors, "new_breaking": new, "breaking_fresh": [e for e in fresh if e["breaking"]],
              "top": fresh[:10],
              "trends": [{"title": t["title"], "source": t["source"], "ratio": t["ratio"], "url": t["url"]}
                         for t in trends]}
    if a.backtest:
        days = {}
        for e in events:
            if e["crossed_at"]:
                d = e["crossed_at"][:10]
                if dt.datetime.fromisoformat(e["crossed_at"]) >= NOW - dt.timedelta(days=a.backtest):
                    days.setdefault(d, []).append({"title": e["title"], "score": e["score"], "sources": e["sources"],
                                                   "crossed_at": e["crossed_at"]})
        report["backtest"] = dict(sorted(days.items(), reverse=True))
    text = json.dumps(report, ensure_ascii=False, indent=1, default=str)
    if a.json:
        open(a.json, "w", encoding="utf-8").write(text)
    else:
        print(text)
    print(f"radar: {len(items)} items, {len(events)} events, {len(report['breaking_fresh'])} breaking, "
          f"{len(new)} new, errors {len(errors)}", file=sys.stderr)


if __name__ == "__main__":
    main()
