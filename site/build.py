#!/usr/bin/env python3
"""Static site generator for The Wanted Index.

  python3 build.py [--radar ../radar/out/radar-YYYY-MM-DD.json] [--out ../dist]

Reads the radar's ranked output plus content.json (hand-written notes per product) and writes a complete
static site under <out>/<BASE>. No Amazon images, prices or ratings: the pages show our own demand data.
Every Amazon link carries the Associates tag and rel="sponsored nofollow".
"""
import argparse
import datetime as dt
import glob
import html
import json
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "/shoo-jowa-media/"                      # GitHub Pages project path
ORIGIN = "https://bahatbayshat.github.io"
SITE = "The Wanted Index"
TAGLINE = "What America is searching to buy, ranked by the data."
TAG = "teiglcc-20"
DISCLOSURE = "As an Amazon Associate I earn from qualifying purchases."
CHART_SIZE = 20
WATCH_SIZE = 24
SKIP_WORDS = ("near me", "reddit", "diy", "how to", "recipe", "meaning", "anthropologie", "walmart", "target",
              "costco", "ikea", "etsy", "tiktok", "ideas", "outfit", "aesthetic", "wikipedia", "song", "lyrics",
              "amazon", "best ", "review", "pottery barn", "west elm", "nordstrom", "zara", "h&m", "shein", "temu",
              "sephora", "ulta", "home depot", "lowes", "cvs", "walgreens", "dollar tree", "five below", "michaels",
              "macy", "kohl", "sam's", "sams club", "bjs", "best buy", "tj maxx", "marshalls", "kmart", "big w",
              "aldi", "trader joe", "dollar general", "argos", "tesco", "bath and body", "nearby", "recall",
              " uk", " nz", "australia", "canada", "india", "ireland", "philippines", "south africa",
              "baby", "infant", "newborn", "co sleeping", "co-sleeping", "pregnan")
TYPED_SKIP = ("near me", "nearby", "reddit", " uk", " nz", "australia", "canada", "india", "ireland", "philippines",
              "south africa", "baby", "infant", "newborn", "co sleeping", "co-sleeping", "pregnan")
RECALLS_URL = "https://www.cpsc.gov/Recalls"
# The distortion we leave out has been reported by others too. Linked from the method page.
REPORTED = ('<a href="https://dev.to/veridata/google-trends-us-data-was-distorted-for-15-weeks-in-2026-how-to-spot-it-and-'
            'fix-your-numbers-4loh" rel="noopener">Other analysts have reported the same distortion</a> in Google\'s US '
            'data for these weeks. A leading explanation is that searches issued by AI systems were counted alongside '
            'searches typed by people. Google has not confirmed a cause.')


def esc(s):
    return html.escape(str(s), quote=True)


def slug(term):
    return re.sub(r"[^a-z0-9]+", "-", term.lower()).strip("-")


def amazon(query):
    return "https://www.amazon.com/s?k=" + "+".join(query.split()) + "&tag=" + TAG


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0


def title_case(term):
    small = {"for", "and", "of", "the", "off", "a", "in", "on", "with"}
    words = term.split()
    return " ".join(w if (w in small and i) else w[:1].upper() + w[1:] for i, w in enumerate(words))


# ---------- numbers and wording -------------------------------------------------
def median(xs):
    xs = sorted(xs)
    n = len(xs)
    if not n:
        return 0.0
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2.0


def times_text(ratio):
    """'about 4.6 times' in running text."""
    if ratio >= 5:
        return "more than 5 times"
    return "about %s times" % ("%.1f" % ratio).rstrip("0").rstrip(".")


def ratio_short(ratio):
    """Compact figure for labels and tables: 6x, 2.4x, +13%, -22%, level."""
    if ratio >= 3:
        return "%dx" % round(ratio)
    if ratio >= 1.95:
        return "%.1fx" % ratio
    if ratio >= 1.08:
        return "+%d%%" % round((ratio - 1) * 100)
    if ratio <= 0.92:
        return "−%d%%" % round((1 - ratio) * 100)
    return "level"


def is_new(m):
    return m["year_ago"] < 2 and m["recent"] >= 6


def movement(row):
    """Movement against the same four weeks last year: (figure, direction, words after the figure)."""
    m = row["metrics"]
    if is_new(m):
        return "new", "up", " this year"
    yoy = m["yoy"]
    if yoy >= 1.95:
        return ratio_short(yoy), "up", " last year"
    if yoy >= 1.08:
        return ratio_short(yoy), "up", " vs last year"
    if yoy <= 0.92:
        return ratio_short(yoy), "down", " vs last year"
    return "level", "level", " with last year"


def season_chip(row):
    """Short note when a product is running well above its own usual week."""
    h = row["metrics"]["heat"]
    if h < 1.5:
        return ""
    return "%s its usual week" % ("%dx" % round(h) if h >= 3 else "%.1fx" % h)


def vs_last_year(ratio, span):
    if ratio >= 1.95:
        return "US searches over %s ran at %s the level of the same weeks last year." % (span, times_text(ratio))
    if ratio >= 1.08:
        return "US searches over %s are up %d%% on the same weeks last year." % (span, round((ratio - 1) * 100))
    if ratio <= 0.92:
        return "US searches over %s are down %d%% on the same weeks last year." % (span, round((1 - ratio) * 100))
    return "US searches over %s are level with the same weeks last year." % span


def movement_sentence(row, full=False):
    m = row["metrics"]
    if is_new(m):
        bits = ["Almost nobody in the US searched for this in these weeks a year ago. Now they do."]
    else:
        bits = [vs_last_year(m["yoy"], "the last four weeks")]
    if m["heat"] >= 1.5:
        bits.append("They are running at %s this product's usual week." % times_text(m["heat"]))
    if full or len(bits) == 1:
        a = m["annual"]
        if a >= 1.95:
            bits.append("Across the weeks we count this year, interest ran at %s last year's level." % times_text(a))
        elif a >= 1.08:
            bits.append("Across the weeks we count this year, interest is up %d%% on last year." % round((a - 1) * 100))
        elif a <= 0.92:
            bits.append("Across the weeks we count this year, interest is down %d%% on last year." % round((1 - a) * 100))
        else:
            bits.append("Across the weeks we count this year, interest is level with last year.")
    return " ".join(bits)


def week_start(edition, position, n=104):
    """Start date of the week at `position` in an n-week series that ends on the last complete week."""
    last_week = edition - dt.timedelta(days=(edition.weekday() + 1) % 7 + 7)
    return last_week - dt.timedelta(weeks=n - 1 - position)


def audit(rows):
    """How the left-out weeks compare with the rest of the year, this year and the year before (medians)."""
    this, before, positions = [], [], set()
    for r in rows:
        s, out = r["metrics"]["series"], set(r["metrics"].get("left_out", []))
        inside = [i for i in range(52, 104) if i in out]
        outside = [i for i in range(52, 98) if i not in out]       # the last six weeks are holiday season
        if not inside or not outside:
            continue
        positions |= set(inside)
        this.append(mean(s[i] for i in inside) / max(mean(s[i] for i in outside), 0.5))
        before.append(mean(s[i - 52] for i in inside) / max(mean(s[i - 52] for i in outside), 0.5))
    if not this:
        return None
    return {"n": len(this), "this": median(this), "before": median(before),
            "up": sum(1 for x in this if x >= 1.25), "first": min(positions), "last": max(positions)}


# ---------- charts -----------------------------------------------------------------
def runs(flags):
    """[(start, end)] for each run of True values."""
    out, start = [], None
    for i, f in enumerate(flags):
        if f and start is None:
            start = i
        if not f and start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, len(flags) - 1))
    return out


def waveform(series, left_out=(), w=320, h=56, n=60):
    """Mirrored bar strip of the last n weeks. First four bars = these weeks last year, last four = now.
    Weeks that do not count are drawn as a thin dotted line."""
    off = len(series) - n
    v = series[-n:]
    out = {i - off for i in left_out if i >= off}
    top = max([x for i, x in enumerate(v) if i not in out] + [1])
    bw = w / float(n)
    bars = []
    for a, b in runs([i in out for i in range(n)]):          # weeks that do not count: one thin flat line
        bars.append('<rect class="wf-out" x="%.1f" y="%.1f" width="%.1f" height="1.5"/>'
                    % (a * bw + 2, h / 2.0 - 0.75, (b - a + 1) * bw - 4))
    for i, x in enumerate(v):
        if i in out:
            continue
        bh = max(3.0, min(x / float(top), 1.0) * (h - 4))
        y = (h - bh) / 2.0
        cls = "wf-now" if i >= n - 4 else ("wf-then" if (n - 56) <= i < (n - 52) else "wf-bar")
        bars.append('<rect class="%s" x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="1"/>'
                    % (cls, i * bw + 0.8, y, bw - 1.6, bh))
    return ('<svg class="waveform" viewBox="0 0 %d %d" role="img" aria-label="Weekly US search interest, last %d weeks" '
            'preserveAspectRatio="none">%s</svg>' % (w, h, n, "".join(bars)))


def big_chart(series, edition, left_out=(), animate=False):
    """Two-year weekly line chart with the compared periods marked and the left-out weeks shown as a gap."""
    W, H, L, R, T, B = 480, 270, 38, 12, 30, 36
    n = len(series)
    out = set(left_out)
    iw, ih = W - L - R, H - T - B
    top = max([val for i, val in enumerate(series) if i not in out] + [10])
    x = lambda i: L + iw * i / float(n - 1)
    y = lambda val: T + ih * (1 - min(val, top) / float(top))
    lines, areas = [], []
    for a, b in runs([i not in out for i in range(n)]):
        pts = " ".join("%.1f,%.1f" % (x(i), y(series[i])) for i in range(a, b + 1))
        areas.append('<polygon class="area" points="%.1f,%.1f %s %.1f,%.1f"/>' % (x(a), y(0), pts, x(b), y(0)))
        lines.append('<polyline class="line" pathLength="1" points="%s"/>' % pts)
    band = lambda a, b, cls: ('<rect class="%s" x="%.1f" y="%d" width="%.1f" height="%d"/>'
                              % (cls, x(a) - 3, T, x(b) - x(a) + 6, ih))
    gaps = ""
    for a, b in runs([i in out for i in range(n)]):
        gaps += ('<rect class="band-out" x="%.1f" y="%d" width="%.1f" height="%d"/>'
                 '<text class="mark out" x="%.1f" y="%d" text-anchor="middle">not counted</text>'
                 % (x(a) - 2, T, x(b) - x(a) + 4, ih, (x(a) + x(b)) / 2.0, T + ih + 0 - 8))
    ticks = []
    for i in range(n):
        d = week_start(edition, i, n)
        if d.day <= 7 and d.month in (1, 7):
            ticks.append((i, d.strftime("%b %Y")))
    grid = "".join('<line class="grid" x1="%d" x2="%d" y1="%.1f" y2="%.1f"/><text class="axis" x="%d" y="%.1f" '
                   'text-anchor="end">%d</text>' % (L, W - R, y(val), y(val), L - 8, y(val) + 4, lab)
                   for val, lab in ((0, 0), (top / 2.0, 50), (top, 100)))
    xt = "".join('<text class="axis" x="%.1f" y="%d" text-anchor="middle">%s</text>' % (x(i), H - 14, esc(lab))
                 for i, lab in ticks)
    return ('<svg class="bigchart%s" viewBox="0 0 %d %d" role="img" '
            'aria-label="US search interest by week over two years. The last four weeks and the same four weeks a year '
            'earlier are highlighted. Weeks that are not counted appear as a gap.">'
            '%s%s%s%s%s%s'
            '<text class="mark then" x="%.1f" y="%d" text-anchor="middle">these weeks last year</text>'
            '<text class="mark now" x="%.1f" y="%d" text-anchor="end">now</text>%s</svg>'
            % (" draw" if animate else "", W, H, grid, gaps, band(n - 56, n - 53, "band-then"),
               band(n - 4, n - 1, "band-now"), "".join(areas), "".join(lines),
               x(n - 54.5), T - 8, x(n - 1) + 3, T - 8, xt))


# ---------- page shell -------------------------------------------------------------
def page(title, description, path, body, edition, extra_head="", og="assets/og.png"):
    canonical = ORIGIN + BASE + path
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{canonical}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="website">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{origin}{base}{og}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{base}assets/favicon.svg" type="image/svg+xml">
<link rel="preload" href="{base}assets/bricolage-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{base}assets/site.css">
{extra}
</head>
<body>
<a class="skip" href="#main">Skip to the chart</a>
<header class="masthead">
  <a class="wordmark" href="{base}">{site}</a>
  <nav aria-label="Site">
    <a href="{base}">The chart</a>
    <a href="{base}method/">How it works</a>
    <a href="{base}about/">About</a>
  </nav>
</header>
<main id="main">
{body}
</main>
<footer class="foot">
  <p class="foot-disclosure">{disclosure} When you buy through a link on this site, Amazon pays us a small commission. It costs you nothing, and no brand can pay for a place on the chart.</p>
  <p>Data: Google Trends and Google autocomplete for the United States, plus the trend reports named on each page. Edition of {edition}.</p>
  <p><a href="{base}method/">How the ranking works</a> <a href="{base}about/">About and disclosure</a></p>
</footer>
</body>
</html>
""".format(title=esc(title), desc=esc(description), canonical=canonical, origin=ORIGIN, base=BASE, site=SITE,
           body=body, disclosure=DISCLOSURE, edition=edition.strftime("%B %-d, %Y"), extra=extra_head, og=og)


# ---------- content pieces ---------------------------------------------------------
def name_of(row, content):
    return content.get(row["term"], {}).get("name") or title_case(row["term"])


def variants(row):
    """Up to four narrower searches that people actually type, as Amazon links."""
    term = row["term"].lower()
    out, seen = [], set()
    for s in row["suggest"]["web"]:
        s_l = s.lower().strip()
        if not s_l.startswith(term) or s_l == term or s_l in seen:
            continue
        if any(w in s_l for w in SKIP_WORDS):
            continue
        seen.add(s_l)
        out.append(s_l)
        if len(out) == 4:
            break
    return out


def source_line(row):
    return "%s (%s): %s" % (row["source_name"], row["trend"], row["signal"])


def is_nolink(row, content):
    return bool(content.get(row["term"], {}).get("nolink"))


def buy_html(row, content, big=False, label="See it on Amazon"):
    """The Amazon button, or a pointer to the safety notice for products we refuse to link."""
    if is_nolink(row, content):
        return '<a class="nobuy" href="%sp/%s/#safety">Why we do not link to this</a>' % (BASE, slug(row["term"]))
    return ('<a class="buy%s" href="%s" rel="sponsored nofollow noopener" target="_blank">%s</a>'
            % (" buy-big" if big else "", esc(row["amazon_url"]), esc(label)))


def move_html(row):
    figure, direction, words = movement(row)
    arrow = {"up": "&#8593;", "down": "&#8595;", "level": "="}[direction]
    chip = season_chip(row)
    return ('<div class="move move-%s"><span class="move-main"><span aria-hidden="true">%s</span> %s'
            '<span class="move-note">%s</span></span>%s</div>'
            % (direction, arrow, esc(figure), esc(words),
               '<span class="season">%s</span>' % esc(chip) if chip else ""))


def row_html(rank, row, content):
    nm = name_of(row, content)
    m = row["metrics"]
    return """<li class="entry">
  <div class="rank" aria-hidden="true">{rank}</div>
  <div class="what">
    <h3><a href="{base}p/{slug}/">{name}</a></h3>
    <p class="why">{why}</p>{flag}
  </div>
  {move}
  <a class="wave" href="{base}p/{slug}/" tabindex="-1" aria-hidden="true">{wave}</a>
  {buy}
</li>""".format(rank=rank, base=BASE, slug=slug(row["term"]), name=esc(nm),
               why=esc(content.get(row["term"], {}).get("line") or source_line(row)),
               move=move_html(row), wave=waveform(m["series"], m.get("left_out", ())),
               buy=buy_html(row, content),
               flag=('\n    <p class="flag"><a href="%sp/%s/#safety">Safety note</a></p>' % (BASE, slug(row["term"])))
               if content.get(row["term"], {}).get("safety") and not is_nolink(row, content) else "")


def index_page(data, content, edition, rest=(), total=0):
    ranked = data["ranked"]
    top = ranked[0]
    nm = name_of(top, content)
    hero = """<section class="hero">
  <h1>{tagline}</h1>
  <p class="edition">Chart for the week of {week}. The top {n} of {total} products ranked, with {w} more on watch.</p>
  <p class="plain-disclosure">We earn a commission when you buy through our Amazon links. The ranking comes from search data, never from payment.</p>
</section>
<section class="numberone" aria-labelledby="no1">
  <p class="no1-label">Number one on this chart</p>
  <h2 id="no1"><a href="{base}p/{slug}/">{name}</a></h2>
  <div class="no1-body">
    {chart}
    <div class="no1-text">
      <p class="no1-move">{sentence}</p>
      <p class="no1-why">{why}</p>
      <p class="actions">{buy}
      <a class="more" href="{base}p/{slug}/">Read why it ranks first</a></p>
    </div>
  </div>
</section>""".format(tagline=esc(TAGLINE), week=edition.strftime("%B %-d, %Y"), n=len(ranked), w=len(data["watchlist"]),
                     total=total or len(ranked),
                     base=BASE, slug=slug(top["term"]), name=esc(nm),
                     chart=big_chart(top["metrics"]["series"], edition, top["metrics"].get("left_out", ()), animate=True),
                     sentence=esc(movement_sentence(top)),
                     why=esc(content.get(top["term"], {}).get("line") or source_line(top)),
                     buy=buy_html(top, content, big=True))
    rows = "\n".join(row_html(i, r, content) for i, r in enumerate(ranked[1:], 2))
    key = """<p class="key"><span class="k k-then"></span> these weeks last year <span class="k k-now"></span> the last four weeks
  <span class="key-note">Each strip is 60 weeks of US search interest. The figure beside it compares the last four weeks with the same weeks last year. The thin line is <a href="{base}method/#left-out">weeks we do not count</a>.</span></p>""".format(base=BASE)
    watch = ""
    if data["watchlist"]:
        items = "\n".join(
            "<li><strong>{name}</strong>{link}</li>".format(
                name=esc(name_of(r, content)),
                link="" if is_nolink(r, content) else
                '<a href="%s" rel="sponsored nofollow noopener" target="_blank">See it on Amazon</a>' % esc(r["amazon_url"]))
            for r in data["watchlist"])
        watch = """<section class="watch" aria-labelledby="watch-h">
  <h2 id="watch-h">On watch</h2>
  <p>A trend report names these, but US search data is still too thin to rank them. If the searches arrive, they join the chart.</p>
  <ul>{items}</ul>
</section>""".format(items=items)
    how = """<section class="how" aria-labelledby="how-h">
  <h2 id="how-h">How a product gets on the chart</h2>
  <p>For each edition we take the products named in fresh trend reports and check each one against what people in the United States are searching for. A product climbs for two reasons. Its searches are higher than in the same weeks a year ago, or they are running well above its own usual week. Each entry shows both figures, so you can tell a new craze from a yearly rush.</p>
  <p>We do not test products and we do not take payment for placement. <a href="{base}method/">Read the full method</a>.</p>
</section>""".format(base=BASE)
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": SITE + ", week of " + edition.isoformat(),
          "itemListElement": [{"@type": "ListItem", "position": i, "name": name_of(r, content),
                               "url": ORIGIN + BASE + "p/" + slug(r["term"]) + "/"} for i, r in enumerate(ranked, 1)]}
    outside = ""
    if rest:
        lis = []
        for r in rest:
            figure, direction, words = movement(r)
            lis.append('<li><span class="n" aria-hidden="true">%d</span><a href="%sp/%s/">%s</a>'
                       '<span class="fig move-%s">%s%s</span></li>' % (
                           len(ranked) + len(lis) + 1, BASE, slug(r["term"]), esc(name_of(r, content)),
                           direction, esc(figure), esc(words)))
        outside = """<section class="outside" aria-labelledby="out-h">
  <h2 id="out-h">Just outside the top {n}</h2>
  <p>Ranked, with enough US search data to read. Each has its own page with the full figures.</p>
  <ol start="{start}">{lis}</ol>
</section>""".format(n=len(ranked), start=len(ranked) + 1, lis="".join(lis))
    body = hero + '\n<section class="chart" aria-labelledby="chart-h">\n<h2 id="chart-h">The rest of the chart</h2>\n' \
        + key + '\n<ol class="entries" start="2">\n' + rows + "\n</ol>\n</section>\n" + outside + watch + how
    return page("%s: %s" % (SITE, TAGLINE), "A chart of the products Americans are searching for, ranked by live "
                "Google search data. Updated %s." % edition.strftime("%B %-d, %Y"), "", body, edition,
                '<script type="application/ld+json">%s</script>' % json.dumps(ld))


def pick_page(rank, row, content, edition, ranked, total=0):
    c = content.get(row["term"], {})
    nm = name_of(row, content)
    m = row["metrics"]
    figure, direction, words = movement(row)
    typed = [s for s in row["suggest"]["web"] if not any(w in s.lower() for w in TYPED_SKIP)][:8]
    nolink = is_nolink(row, content)
    safety_html = ""
    if c.get("safety"):
        safety_html = ('<aside class="safety" id="safety"><h2>Safety notice</h2><p>%s</p>'
                       '<p><a href="%s" rel="noopener">Search the official US recall list</a></p></aside>'
                       % (esc(c["safety"]), RECALLS_URL))
    typed_html = ""
    if typed:
        typed_html = '<section aria-labelledby="typed-h"><h2 id="typed-h">What people type</h2>' \
            '<p>These are live Google completions in the US. They show what shoppers want from this product.</p><ul class="typed">' \
            + "".join("<li>%s</li>" % esc(s) for s in typed) + "</ul></section>"
    vs = [] if (nolink or c.get("safety")) else variants(row)     # one careful link only when safety is in question
    var_html = ""
    if vs:
        var_html = '<section aria-labelledby="var-h"><h2 id="var-h">Popular versions</h2><ul class="variants">' + "".join(
            '<li><a href="%s" rel="sponsored nofollow noopener" target="_blank">%s</a></li>' % (esc(amazon(v)), esc(v))
            for v in vs) + '</ul><p class="fine">Each link opens that search on Amazon.</p></section>'
    check_html = ""
    if c.get("check"):
        check_html = '<section aria-labelledby="check-h"><h2 id="check-h">Before you buy</h2><ul class="check">' \
            + "".join("<li>%s</li>" % esc(x) for x in c["check"]) + "</ul></section>"
    parts = row["parts"]
    bars = "".join(
        '<li><span class="pl">%s</span><span class="pb"><i style="width:%d%%"></i></span><span class="pv">%s of %d</span></li>'
        % (esc(lbl), round(100.0 * parts[k] / mx), ("%.0f" % parts[k]), mx)
        for k, lbl, mx in (("rising", "Rising against last year", 35), ("season", "In demand right now", 20),
                           ("steady", "Steady, real demand", 15), ("intent", "Shopping intent", 15),
                           ("payout", "Value per sale", 10), ("fresh", "Fresh trend report", 5)))
    others = [r for r in ranked if r["term"] != row["term"]][:5]
    more = "".join('<li><a href="%sp/%s/">%s</a></li>' % (BASE, slug(r["term"]), esc(name_of(r, content))) for r in others)
    body = """<article class="pick">
  <p class="crumb"><a href="{base}">The chart</a></p>
  <p class="pick-rank">Number {rank} of {total}</p>
  <h1>{name}</h1>
  <p class="lede">{lede}</p>
  {safety}
  {action}
  <section aria-labelledby="data-h">
    <h2 id="data-h">The search data</h2>
    {chart}
    <p class="fine">Google Trends, United States, weekly. The scale is an index: 100 is this product's highest counted week in the period shown.{gapnote}</p>
    <p>{sentence}</p>
    <dl class="facts">
      <div><dt>Last 4 weeks against the same weeks last year</dt><dd class="move-{dir}">{label}</dd></div>
      <div><dt>Last 12 weeks against the same weeks last year</dt><dd>{y12}</dd></div>
      <div><dt>Now against its usual week</dt><dd>{heat}</dd></div>
      <div><dt>Weeks with searches, of the {counted} we count</dt><dd>{active}</dd></div>
    </dl>
  </section>
  <section aria-labelledby="why-h">
    <h2 id="why-h">Why it is on the chart</h2>
    <p>{source_text}</p>
    <ul class="parts">{bars}</ul>
    <p class="fine">Chart score: {score} out of 100. <a href="{base}method/">How the score works</a>.</p>
  </section>
  {typed}
  {variants}
  {check}
  <section aria-labelledby="more-h"><h2 id="more-h">Also on the chart</h2><ul class="also">{more}</ul></section>
</article>""".format(base=BASE, rank=rank, total=total or len(ranked), name=esc(nm),
                    lede=esc(c.get("what") or source_line(row)), safety=safety_html,
                    action="" if nolink else (
                        '<p class="actions">%s</p>\n  <p class="plain-disclosure">We earn a commission if you buy '
                        'through this link.</p>' % buy_html(row, content, big=True, label=(
                            "See %s on Amazon" % c["plural"]) if c.get("plural") else "See it on Amazon")),
                    chart=big_chart(m["series"], edition, m.get("left_out", ())),
                    sentence=esc(movement_sentence(row, full=True)), dir=direction,
                    label=esc("new" if is_new(m) else ratio_short(m["yoy"])), y12=esc(ratio_short(m["yoy12"])),
                    heat=esc(ratio_short(m["heat"])), counted=m["counted"], active=m["active"],
                    gapnote=(' The gap marks <a href="%smethod/#left-out">weeks we do not count</a>.' % BASE)
                    if m.get("left_out") else "",
                    source_text=esc("Source: %s, published %s. What it reported: %s. We then checked the claim against "
                                    "US searches, and the chart above is the result." % (
                                        row["source_name"], row.get("source_when") or
                                        dt.date.fromisoformat(row["source_published"]).strftime("%B %-d, %Y"),
                                        row["signal"])),
                    bars=bars, score=("%.0f" % row["score"]), typed=typed_html, variants=var_html, check=check_html,
                    more=more)
    desc = "%s is number %d on the chart of what America is searching to buy. See the two-year search data and what to check before you buy." % (nm, rank)
    own = "assets/og/%s.png" % slug(row["term"])
    return page("%s: why America is searching for it | %s" % (nm, SITE), desc, "p/%s/" % slug(row["term"]), body, edition,
                og=own if os.path.exists(os.path.join(HERE, own)) else "assets/og.png")


def method_page(data, edition, measured, facts, used, pending, control=None):
    srcs = "".join('<li><a href="%s" rel="noopener">%s</a>, published %s</li>' % (
        esc(s["url"]), esc(s["name"]),
        s.get("published_label") or dt.date.fromisoformat(s["published"]).strftime("%B %-d, %Y"))
        for k, s in data["sources"].items() if k in used)
    waiting = ""
    if pending:
        waiting = " %d more products named in this season's reports are waiting for their data and will join the next edition." % pending
    left = ""
    if facts:
        if not control:
            verdict = REPORTED + (" All %d products here come from trend reports, so we are also measuring everyday "
                                  "products that no report named. The result will be published here." % facts["n"])
        elif control["this"] >= 1.25:
            verdict = ("To test it, we measured %d everyday products that no trend report named, such as %s. %d of them "
                       "show the same jump. The typical one was searched %.1f times as much in those weeks, against %.1f "
                       "times a year earlier. So the cause is not the trends. "
                       % (control["n"], esc(control["examples"]), control["up"], control["this"], control["before"])
                       ) + REPORTED
        else:
            verdict = ("To test it, we measured %d everyday products that no trend report named, such as %s. They do not "
                       "show the jump: the typical one was searched %.1f times as much in those weeks. So the jump is tied "
                       "to the products the reports picked, and we cannot say what caused it."
                       % (control["n"], esc(control["examples"]), control["this"]))
        first = week_start(edition, facts["first"])
        last = week_start(edition, facts["last"]) + dt.timedelta(days=6)
        left = """
  <h2 id="left-out">Weeks we do not count</h2>
  <p>From {first} to {last}, the index jumps in the same weeks for products that have nothing to do with each other. Across the {n} products we measured for this edition, the typical product was searched {this} times as much in those weeks as in the rest of the year. In the same weeks a year earlier, the figure was {before}.</p>
  <p>The jump starts and ends in the same weeks for products as different as stand mixers, eyeliner and podcast microphones. Shoppers do not move in step like that. {verdict}</p>
  <p>So those {k} weeks stay out of every comparison on this site, and the charts show them as a gap. That way a spring spike cannot pass for a trend today. {up} of the {n} products show the jump.</p>""".format(
            first=first.strftime("%B %-d"), last=last.strftime("%B %-d, %Y"), n=facts["n"],
            this=("%.1f" % facts["this"]), before=("%.1f" % facts["before"]),
            k=facts["last"] - facts["first"] + 1, up=facts["up"], verdict=verdict)
    body = """<article class="prose">
  <h1>How the chart works</h1>
  <p class="lede">The Wanted Index answers one question in each edition: which products are people in the United States searching for right now, and is that more than before?</p>
  <h2>Where the candidates come from</h2>
  <p>We do not pick products by taste. Each candidate is named in a published trend report. This edition draws on:</p>
  <ul>{srcs}</ul>
  <h2>How each one is checked</h2>
  <p>A trend report can be global, or it can be a guess about next year. So every candidate goes through the same two checks against live US data before it can rank.</p>
  <ol>
    <li>Google Trends, United States, week by week for five years. We compare the last 4 weeks and the last 12 weeks with the same weeks a year earlier. We also compare the last 4 weeks with the product's own usual week.</li>
    <li>Google and YouTube autocomplete in the United States. We look at whether the product name completes from its first few letters, and how many completions are shopping phrases.</li>
  </ol>
  <h2>How the score adds up</h2>
  <p>The score runs from 0 to 100.</p>
  <ul>
    <li>Rising against last year, up to 35 points. Each comparison sets this year against the same weeks of last year, so a rush that comes every December earns nothing here.</li>
    <li>In demand right now, up to 20 points. This is how far the last 4 weeks run above the product's usual week. A yearly rush does earn points here, because people are buying it now.</li>
    <li>Steady, real demand, up to 15 points. A product searched in most weeks of the year beats one that appears in a few.</li>
    <li>Shopping intent, up to 15 points, from the completions.</li>
    <li>Value per sale, up to 10 points. This is the one part tied to our income, and we show it openly.</li>
    <li>Fresh trend report, up to 5 points.</li>
  </ul>{left}
  <h2>What the chart cannot tell you</h2>
  <p>Search interest is not sales, and Google Trends is an index, not a count. A product can rise from a very small base. When a product is searched in fewer than half the weeks we count, or its numbers are too small to read, we keep it on watch instead of ranking it.</p>
  <p>We do not test products, and nothing here is a review. Each page gives the data and a short list of things to check before you buy.</p>
  <h2>When it updates</h2>
  <p>The chart is rebuilt from fresh data for each edition. This edition was built on {edition} and measured {measured} products.{waiting}</p>
</article>""".format(srcs=srcs, edition=edition.strftime("%B %-d, %Y"), measured=measured, left=left, waiting=waiting)
    return page("How the chart works | " + SITE, "The sources, the checks and the scoring behind The Wanted Index.",
                "method/", body, edition)


def about_page(edition):
    body = """<article class="prose">
  <h1>About and disclosure</h1>
  <p class="lede">The Wanted Index is an independent chart of what America is searching to buy.</p>
  <h2>How this site earns money</h2>
  <p>{disclosure} That means some links on this site are affiliate links to Amazon.com. If you buy after following one, Amazon pays us a small commission, and the price you pay stays the same.</p>
  <p>No brand, seller or agency can pay for a place on the chart. The ranking is produced by the method on the <a href="{base}method/">How it works</a> page, and the score for every product is shown on its page.</p>
  <h2>What we are not</h2>
  <p>We are not a review site. We do not test, handle or rate products, and we do not show Amazon prices, ratings or photos. We show search data, and we link to Amazon so you can see what is on sale today.</p>
  <h2>Your privacy</h2>
  <p>This site sets no cookies, runs no tracking scripts and loads nothing from other sites. Amazon has its own privacy terms once you follow a link there.</p>
</article>""".format(disclosure=DISCLOSURE, base=BASE)
    return page("About and disclosure | " + SITE, "Who makes The Wanted Index, how it earns money and what it does not do.",
                "about/", body, edition)


def build(radar_path, out_root):
    with open(radar_path, encoding="utf-8") as f:
        data = json.load(f)
    content = {}
    cpath = os.path.join(HERE, "content.json")
    if os.path.exists(cpath):
        with open(cpath, encoding="utf-8") as f:
            content = json.load(f)
    edition = dt.date.fromisoformat(data["edition"])
    measured = len(data["ranked"]) + len(data["watchlist"])
    facts = audit(data["ranked"] + data["watchlist"])
    used = {r["source"] for r in data["ranked"] + data["watchlist"]}
    pending = len(data.get("failed", []))
    control = audit(data.get("controls", [])) if len(data.get("controls", [])) >= 4 else None
    if control:
        names = [c["term"] for c in data["controls"][:3]]
        control["examples"] = ", ".join(names[:-1]) + " and " + names[-1]
    ranked_all = data["ranked"]
    data["ranked"] = ranked_all[:CHART_SIZE]
    data["watchlist"] = data["watchlist"][:WATCH_SIZE]
    out = os.path.join(out_root, BASE.strip("/"))
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    shutil.copytree(os.path.join(HERE, "assets"), os.path.join(out, "assets"))
    ranked = data["ranked"]

    def write(rel, text):
        p = os.path.join(out, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)

    write("index.html", index_page(data, content, edition, rest=ranked_all[CHART_SIZE:], total=len(ranked_all)))
    urls = [""]
    for i, r in enumerate(ranked_all, 1):
        rel = "p/%s/" % slug(r["term"])
        write(rel + "index.html", pick_page(i, r, content, edition, ranked, total=len(ranked_all)))
        urls.append(rel)
    write("method/index.html", method_page(data, edition, measured, facts, used, pending, control))
    write("about/index.html", about_page(edition))
    urls += ["method/", "about/"]
    write("404.html", page("Page not found | " + SITE, "That page is not on the chart.", "404.html",
                           '<article class="prose"><h1>That page is not on the chart</h1><p>It may have dropped off in a '
                           'newer edition. <a href="%s">See the chart</a>.</p></article>' % BASE, edition))
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join("<url><loc>%s%s%s</loc><lastmod>%s</lastmod></url>\n" % (ORIGIN, BASE, u, edition.isoformat()) for u in urls)
          + "</urlset>\n")
    write("robots.txt", "User-agent: *\nAllow: /\nSitemap: %s%ssitemap.xml\n" % (ORIGIN, BASE))
    kpath = os.path.join(HERE, "indexnow.key")            # public key file that lets us notify search engines
    if os.path.exists(kpath):
        key = open(kpath).read().strip()
        write(key + ".txt", key)
    with open(os.path.join(out, "urls.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(ORIGIN + BASE + u for u in urls) + "\n")
    open(os.path.join(out, ".nojekyll"), "w").close()
    print("built %d pages -> %s" % (len(urls) + 1, out))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--radar", default="")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "dist"))
    a = ap.parse_args()
    radar = a.radar or sorted(glob.glob(os.path.join(HERE, "..", "radar", "out", "radar-*.json")))[-1]
    build(radar, os.path.abspath(a.out))
