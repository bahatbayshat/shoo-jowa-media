#!/usr/bin/env python3
"""Builds the social posting queue for an edition: one post per product with a story to tell.

  python3 social.py            # writes ../social/queue.json and ../social/queue.md

A post is plain text (at most 480 characters, one link to the product's page on the site) plus the product's
1080x1350 card from cards.py. Posts link to our own pages, never straight to Amazon. Nothing is published
here: the queue is input for a posting tool once the owner has connected an account and approved posting.
"""
import datetime as dt
import glob
import json
import os

import build as site

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "social")
LIMIT = 480


def url_of(row):
    return site.ORIGIN + site.BASE + "p/%s/" % site.slug(row["term"])


def last_year_clause(m):
    y = m["yoy"]
    if y >= 1.08:
        return "up %d%% on the same weeks last year" % round((y - 1) * 100)
    if y <= 0.92:
        return "down %d%% on the same weeks last year" % round((1 - y) * 100)
    return "level with the same weeks last year"


def cap(text):
    return text[0].upper() + text[1:]


def post_for(rank, row, name, plural, safety, variant):
    """One post, or None when the product has no story this edition. `plural` reads better in a sentence."""
    m = row["metrics"]
    link = url_of(row)
    if site.is_new(m):
        text = ("A year ago almost nobody in the US searched for %s. Now it is No. %d on our chart of what America "
                "is searching to buy. The data: %s" % (plural, rank, link))
        kind = "new"
    elif m["yoy"] >= 1.95:
        kind = "rising"
        if variant % 2 == 0:
            text = ("%s are among the fastest-rising product searches in America right now. Over the last four "
                    "weeks, US searches ran at %s the level of the same weeks last year. The chart and the numbers "
                    "behind it: %s" % (cap(plural), site.times_text(m["yoy"]), link))
        else:
            text = ("Search data says %s are having a moment in the US. The last four weeks ran at %s the level of "
                    "the same weeks last year. See the chart: %s" % (plural, site.times_text(m["yoy"]), link))
    elif m["heat"] >= 1.5:
        kind = "in season"
        if variant % 2 == 0:
            text = ("%s are in season. US searches are running at %s their usual week, and they are %s. The chart, "
                    "plus what to check before you buy: %s"
                    % (cap(plural), site.times_text(m["heat"]), last_year_clause(m), link))
        else:
            text = ("It is the season for %s in the US. Searches are at %s their usual week and %s. What the data "
                    "shows, and what to check before buying: %s"
                    % (plural, site.times_text(m["heat"]), last_year_clause(m), link))
    else:
        return None
    if safety:
        text += " Safety note on the page: never heat or microwave one."
    assert len(text) <= LIMIT, (name, len(text))
    return {"term": row["term"], "name": name, "rank": rank, "kind": kind, "text": text, "link": link,
            "image": "site/assets/cards/%s.png" % site.slug(row["term"])}


def main():
    radar = sorted(glob.glob(os.path.join(HERE, "..", "radar", "out", "radar-*.json")))[-1]
    data = json.load(open(radar, encoding="utf-8"))
    content = json.load(open(os.path.join(HERE, "content.json"), encoding="utf-8"))
    edition = dt.date.fromisoformat(data["edition"])
    chart = data["ranked"][:site.CHART_SIZE]
    names = [site.name_of(r, content) for r in chart if not site.is_nolink(r, content)]   # never push an unlinked product
    posts = [{
        "term": "", "name": "The chart", "rank": 0, "kind": "overview",
        "text": ("What America is searching to buy, ranked by live search data. Near the top of this edition: %s. "
                 "The full chart, with the numbers behind every entry: %s"
                 % (", ".join(names[:5]), site.ORIGIN + site.BASE)),
        "link": site.ORIGIN + site.BASE, "image": "site/assets/og.png"}]
    for i, row in enumerate(chart, 1):
        if site.is_nolink(row, content):
            continue                               # we do not promote a product we refuse to link
        c = content.get(row["term"], {})
        p = post_for(i, row, site.name_of(row, content), c.get("plural") or site.name_of(row, content).lower(),
                     bool(c.get("safety")), len(posts))
        if p:
            posts.append(p)
    for day, p in enumerate(posts):
        p["day"] = day                             # one post a day, counted from the day posting starts
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "queue.json"), "w", encoding="utf-8") as f:
        json.dump({"edition": edition.isoformat(), "status": "not published: waiting for a connected account and approval",
                   "posts": posts}, f, indent=1, ensure_ascii=False)
    with open(os.path.join(OUT, "queue.md"), "w", encoding="utf-8") as f:
        f.write("# Posting queue, edition %s\n\nNot published. One post a day once an account is connected and "
                "posting is approved.\n\n" % edition.isoformat())
        for p in posts:
            f.write("## Day %d: %s (%s)\n\n%s\n\nImage: `%s`\n\n" % (p["day"], p["name"], p["kind"], p["text"], p["image"]))
    print("queued %d posts -> %s" % (len(posts), os.path.abspath(OUT)))


if __name__ == "__main__":
    main()
