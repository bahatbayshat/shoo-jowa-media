"""Google Trends demand signal for the JUWWA newsroom.

Reads Google's public "Trending now" RSS for several countries, keeps the tech searches,
and scores each by search volume and by how many countries it trends in.

  python3 trends.py                 # print the top tech searches now
  python3 trends.py --json out.json # also write them as JSON (topic engine input)

radar.py imports src_trends(): one source named "Google Trends", so search demand
can lift an event's score but can never make an event "breaking" on its own.
"""
import argparse, datetime as dt, json, math, re, urllib.request
from concurrent.futures import ThreadPoolExecutor
from xml.etree import ElementTree as ET

GEOS = ["US", "GB", "SA", "AE", "EG", "JO"]          # global reach + Arab focus
NS = {"ht": "https://trends.google.com/trending/rss"}
TECH = re.compile(r"(?i)\b(apple|iphone|ipad|macbook|airpods|ios ?\d*|vision pro|huawei|harmonyos|xiaomi|redmi|"
                  r"oppo|vivo|honor|oneplus|samsung|galaxy|pixel|android|google|gemini|chatgpt|openai|sora|claude|"
                  r"anthropic|grok|xai|deepseek|qwen|meta ai|llama|copilot|microsoft|windows|nvidia|tsmc|asml|"
                  r"intel|amd|qualcomm|snapdragon|tesla|byd|dji|starlink|spacex|tiktok|instagram|whatsapp|"
                  r"youtube|telegram|playstation|ps5|xbox|nintendo|switch 2|steam|robot\w*|ai|a\.i\.|chip\w*|"
                  r"smartphone|5g|6g|wi-?fi|bluetooth|hacked|data breach)\b"
                  r"|آيفون|ايفون|أبل|ابل|هواوي|شاومي|سامسونج|جالكسي|أندرويد|اندرويد|جوجل|غوغل|ذكاء اصطناعي|"
                  r"شات ?جي ?بي ?تي|تيك ?توك|انستغرام|إنستغرام|واتساب|يوتيوب|تيليجرام|تسلا|بلايستيشن|روبوت|شريحة|"
                  r"اختراق")
UA = {"User-Agent": "Mozilla/5.0 (JUWWA trends reader)"}


def traffic(text):
    m = re.match(r"([\d,.]+)\s*([KkMm]?)", (text or "").replace("+", "").strip())
    if not m:
        return 0
    n = float(m.group(1).replace(",", ""))
    return int(n * {"k": 1e3, "m": 1e6}.get(m.group(2).lower(), 1))


def read_geo(geo, timeout=25):
    req = urllib.request.Request(f"https://trends.google.com/trending/rss?geo={geo}", headers=UA)
    root = ET.fromstring(urllib.request.urlopen(req, timeout=timeout).read())
    out = []
    for it in root.iter("item"):
        news = [{"title": n.findtext("ht:news_item_title", "", NS), "url": n.findtext("ht:news_item_url", "", NS),
                 "source": n.findtext("ht:news_item_source", "", NS)} for n in it.findall("ht:news_item", NS)]
        title = it.findtext("title", "")
        if not TECH.search(" ".join([title] + [n["title"] for n in news])):
            continue
        try:
            when = dt.datetime.strptime(it.findtext("pubDate", ""), "%a, %d %b %Y %H:%M:%S %z").astimezone(dt.timezone.utc)
        except ValueError:
            when = dt.datetime.now(dt.timezone.utc)
        out.append({"query": title, "geo": geo, "traffic": traffic(it.findtext("ht:approx_traffic", "", NS)),
                    "time": when, "news": news})
    return out


def tech_trends(geos=GEOS):
    rows, errors = [], []
    with ThreadPoolExecutor(len(geos)) as pool:
        for geo, fut in [(g, pool.submit(read_geo, g)) for g in geos]:
            try:
                rows += fut.result()
            except Exception as e:
                errors.append(f"{geo}: {str(e)[:80]}")
    merged = {}
    for r in rows:
        key = re.sub(r"\W+", " ", r["query"].lower()).strip()
        m = merged.setdefault(key, {"query": r["query"], "geos": [], "traffic": 0, "time": r["time"], "news": []})
        m["geos"].append(r["geo"]); m["traffic"] += r["traffic"]; m["time"] = max(m["time"], r["time"])
        seen = {n["url"] for n in m["news"]}
        m["news"] += [n for n in r["news"] if n["url"] not in seen][:3]
    for m in merged.values():
        m["score"] = round(math.log10(max(m["traffic"], 100)) * (1 + 0.5 * (len(set(m["geos"])) - 1)), 2)
    return sorted(merged.values(), key=lambda m: -m["score"]), errors


def rising(seeds=("AI", "iPhone"), geos=("", "SA"), cat=5, timeframe="now 7-d"):
    """Rising related queries (Google Trends Explore, Computers & Electronics) per seed and region.
    value = percent growth; 'Breakout' is reported as 5000. Needs pytrends (auto-installed)."""
    try:
        from pytrends.request import TrendReq
    except ImportError:
        import subprocess, sys
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "pytrends"], check=False)
        from pytrends.request import TrendReq
    import time
    pt, out = TrendReq(hl="en-US", tz=0, timeout=(10, 25)), []
    for geo in geos:
        for seed in seeds:
            try:
                pt.build_payload([seed], cat=cat, timeframe=timeframe, geo=geo)
                df = pt.related_queries()[seed]["rising"]
                for r in ([] if df is None else df.head(10).to_dict("records")):
                    v = r["value"] if isinstance(r["value"], (int, float)) else 5000
                    out.append({"query": r["query"], "seed": seed, "geo": geo or "WORLD", "rise_pct": int(v)})
            except Exception as e:
                out.append({"error": f"{seed}/{geo or 'WORLD'}: {type(e).__name__}"})
            time.sleep(1.5)
    return out


def interest(keywords, timeframe="now 7-d", geo=""):
    """Mean search interest (0-100, relative to the top keyword) for up to 5 keywords."""
    from pytrends.request import TrendReq
    pt = TrendReq(hl="en-US", tz=0, timeout=(10, 25))
    pt.build_payload(list(keywords)[:5], timeframe=timeframe, geo=geo)
    return pt.interest_over_time().drop(columns="isPartial", errors="ignore").mean().round(1).to_dict()


def src_trends(hours=36):
    """Radar items: one 'Google Trends' source, weight 1-3 by volume, country spread or rise."""
    now = dt.datetime.now(dt.timezone.utc)
    items = []
    for r in rising():
        if "error" in r or r["rise_pct"] < 300:
            continue
        items.append({"title": r["query"], "url": "https://trends.google.com/trends/explore?q=" + urllib.request.quote(r["query"]),
                      "time": now, "source": "Google Trends", "kind": "trends",
                      "weight": min(3.0, 1 + math.log10(r["rise_pct"]) / 2), "rise_pct": r["rise_pct"], "geos": [r["geo"]]})
    for m in tech_trends()[0]:
        if (now - m["time"]).total_seconds() > hours * 3600:
            continue
        lead = m["news"][0] if m["news"] else {"title": "", "url": "https://trends.google.com/trending"}
        items.append({"title": f"{m['query']} — {lead['title']}".strip(" —"), "url": lead["url"], "time": m["time"],
                      "source": "Google Trends", "kind": "trends", "weight": min(3.0, 1 + m["score"] / 6),
                      "geos": sorted(set(m["geos"])), "traffic": m["traffic"]})
    return items


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    ap.add_argument("--top", type=int, default=15)
    a = ap.parse_args()
    top, errs = tech_trends()
    for m in top[: a.top]:
        print(f"{m['score']:5.2f}  {m['traffic']:>8,}  {','.join(sorted(set(m['geos']))):<14} {m['query']}  |  "
              f"{(m['news'][0]['title'] if m['news'] else '')[:70]}")
    if errs:
        print("errors:", errs)
    ris = rising()
    for r in sorted([r for r in ris if "error" not in r], key=lambda r: -r["rise_pct"])[: a.top]:
        print(f"rising +{r['rise_pct']:>6}%  {r['geo']:<5} [{r['seed']}] {r['query']}")
    print("rising errors:", [r["error"] for r in ris if "error" in r])
    if a.json:
        json.dump({"trending": [dict(m, time=m["time"].isoformat()) for m in top], "rising": ris},
                  open(a.json, "w"), ensure_ascii=False, indent=1)
