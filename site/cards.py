#!/usr/bin/env python3
"""Share images for The Wanted Index, drawn from the same radar file as the site.

  python3 cards.py            # writes assets/og/<slug>.png (1200x630) for every ranked product
                              # and assets/cards/<slug>.png (1080x1350) for the chart entries we link to

The images carry our own data only: the product name, its movement in US searches and its 60-week strip.
No product photos, no Amazon images, prices or ratings. Needs google-chrome (headless) and Pillow.
Run it before build.py, which copies the assets folder and points each page at its own image.
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import tempfile

import build as site

HERE = os.path.dirname(os.path.abspath(__file__))
INK, COBALT, CORAL, SUN = "#14206b", "#2b4bff", "#ff5436", "#ffc933"
FONT = "file://" + os.path.join(HERE, "assets", "bricolage-latin.woff2")

CSS = """
@font-face{font-family:"Bricolage Grotesque";src:url("%s") format("woff2");font-weight:200 800;font-stretch:75%% 100%%}
html,body{margin:0}
body{background:%s;color:#fff;font-family:"Bricolage Grotesque",sans-serif;overflow:hidden}
.wrap{box-sizing:border-box;width:100%%;height:100%%;display:flex;flex-direction:column}
.top{display:flex;justify-content:space-between;align-items:baseline;font-weight:800;font-stretch:75%%;letter-spacing:-0.01em}
.mark{color:%s}
.rank b{color:%s}
.sub{color:#aab3f5;font-weight:500}
h1{margin:0;font-weight:800;font-stretch:75%%;line-height:0.95;letter-spacing:-0.015em}
.fig{font-weight:600;display:flex;align-items:center;flex-wrap:wrap}
.fig b{font-weight:800;font-stretch:75%%}
.fig .up{color:%s}.fig .down{color:#aab3f5}.fig .level{color:#fff}
.chip{background:%s;color:%s;font-weight:700;border-radius:999px;white-space:nowrap}
.grow{flex:1}
.key{color:#c9cff8;font-weight:500;display:flex;align-items:center}
.key i{display:inline-block;border-radius:3px;margin-right:0.4em}
.key i + span{margin-right:1.4em}
.foot{color:#aab3f5;font-weight:500}
""" % (FONT, INK, SUN, CORAL, "#ff8a73", SUN, INK)


def strip_svg(series, left_out, w, h, n=60):
    """The site's mirrored 60-week strip, sized for an image."""
    off = len(series) - n
    v = series[-n:]
    out = {i - off for i in left_out if i >= off}
    top = max([x for i, x in enumerate(v) if i not in out] + [1])
    bw = w / float(n)
    pad = bw * 0.2
    parts = []
    for a, b in site.runs([i in out for i in range(n)]):
        parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="3" fill="#6f7be0"/>'
                     % (a * bw + 2 * pad, h / 2.0 - 1.5, (b - a + 1) * bw - 4 * pad))
    for i, x in enumerate(v):
        if i in out:
            continue
        bh = max(h * 0.05, min(x / float(top), 1.0) * (h - 4))
        col = CORAL if i >= n - 4 else (SUN if (n - 56) <= i < (n - 52) else "#4a5bd0")
        parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="%s"/>'
                     % (i * bw + pad, (h - bh) / 2.0, bw - 2 * pad, bh, min(4, bw / 4), col))
    return '<svg viewBox="0 0 %d %d" width="%d" height="%d" xmlns="http://www.w3.org/2000/svg">%s</svg>' % (
        w, h, w, h, "".join(parts))


def figure_html(row, size):
    figure, direction, words = site.movement(row)
    chip = site.season_chip(row)
    html = '<span>US searches</span><b class="%s">%s</b><span>%s</span>' % (
        direction, site.esc(figure), site.esc(words.strip()))
    if chip:
        html += '<span class="chip" style="font-size:%dpx;padding:%dpx %dpx">%s</span>' % (
            round(size * 0.62), round(size * 0.16), round(size * 0.42), site.esc(chip))
    return html


def name_size(name, big, mid, small):
    if len(name) <= 13:
        return big
    if len(name) <= 22:
        return mid
    return small


def og_html(row, rank, total, name):
    m = row["metrics"]
    return """<!doctype html><html><head><meta charset="utf-8"><style>%s
body{width:1200px;height:630px}
.wrap{padding:48px 72px 50px}
</style></head><body><div class="wrap">
<div class="top" style="font-size:38px"><span class="mark">The Wanted Index</span><span class="rank"><b>No. %d</b> of %d</span></div>
<h1 style="font-size:%dpx;margin-top:30px">%s</h1>
<div class="fig" style="font-size:42px;margin-top:22px;gap:10px 16px">%s</div>
<div class="grow"></div>
%s
</div></body></html>""" % (CSS, rank, total, name_size(name, 150, 118, 96), site.esc(name), figure_html(row, 42),
                           strip_svg(m["series"], m.get("left_out", ()), 1056, 150))


def card_html(row, rank, total, name, edition):
    m = row["metrics"]
    return """<!doctype html><html><head><meta charset="utf-8"><style>%s
body{width:1080px;height:1350px}
.wrap{padding:64px 72px 60px}
</style></head><body><div class="wrap">
<div class="top" style="font-size:50px"><span class="mark">The Wanted Index</span><span class="rank"><b>No. %d</b></span></div>
<div class="sub" style="font-size:32px;margin-top:10px">What America is searching to buy</div>
<h1 style="font-size:%dpx;margin-top:86px">%s</h1>
<div class="fig" style="font-size:56px;margin-top:44px;gap:18px 20px">%s</div>
<div class="grow"></div>
%s
<div class="key" style="font-size:30px;margin-top:34px"><i style="width:26px;height:26px;background:%s"></i><span>these weeks last year</span><i style="width:26px;height:26px;background:%s"></i><span>the last four weeks</span></div>
<div class="foot" style="font-size:28px;line-height:1.35;margin-top:30px">US Google searches by week, to %s.<br>bahatbayshat.github.io/shoo-jowa-media</div>
</div></body></html>""" % (CSS, rank, name_size(name, 190, 156, 130), site.esc(name), figure_html(row, 56),
                           strip_svg(m["series"], m.get("left_out", ()), 936, 300), SUN, CORAL,
                           edition.strftime("%B %-d, %Y"))


def shoot(html, png, w, h, tmp):
    src = os.path.join(tmp, "card.html")
    with open(src, "w", encoding="utf-8") as f:
        f.write(html)
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=1", "--window-size=%d,%d" % (w, h), "--virtual-time-budget=1500",
                    "--screenshot=" + png, "file://" + src],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=90)
    from PIL import Image
    Image.open(png).convert("RGB").save(png, optimize=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--radar", default="")
    ap.add_argument("--only", default="", help="comma-separated terms, for a quick look")
    a = ap.parse_args()
    radar = a.radar or sorted(glob.glob(os.path.join(HERE, "..", "radar", "out", "radar-*.json")))[-1]
    data = json.load(open(radar, encoding="utf-8"))
    content = json.load(open(os.path.join(HERE, "content.json"), encoding="utf-8"))
    import datetime as dt
    edition = dt.date.fromisoformat(data["edition"])
    ranked = data["ranked"]
    only = {t.strip() for t in a.only.split(",") if t.strip()}
    og_dir, card_dir = os.path.join(HERE, "assets", "og"), os.path.join(HERE, "assets", "cards")
    if not only:
        for d in (og_dir, card_dir):
            shutil.rmtree(d, ignore_errors=True)
    os.makedirs(og_dir, exist_ok=True)
    os.makedirs(card_dir, exist_ok=True)
    tmp = tempfile.mkdtemp()
    n_og = n_card = 0
    for i, row in enumerate(ranked, 1):
        if only and row["term"] not in only:
            continue
        name, s = site.name_of(row, content), site.slug(row["term"])
        shoot(og_html(row, i, len(ranked), name), os.path.join(og_dir, s + ".png"), 1200, 630, tmp)
        n_og += 1
        if i <= site.CHART_SIZE and not site.is_nolink(row, content):
            shoot(card_html(row, i, len(ranked), name, edition), os.path.join(card_dir, s + ".png"), 1080, 1350, tmp)
            n_card += 1
    shutil.rmtree(tmp, ignore_errors=True)
    print("share images: %d, cards: %d" % (n_og, n_card))


if __name__ == "__main__":
    main()
