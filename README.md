# The Wanted Index: source

A US demand radar plus a static site generator. The site ranks products that published trend reports name,
after checking each one against live US search data. It earns through Amazon Associates links (tag `teiglcc-20`).

- Live site: https://bahatbayshat.github.io/shoo-jowa-media/ (served from the `gh-pages` branch)
- This branch (`wanted-index`) holds the tools and the data behind each edition. `main` is unrelated and untouched.

## Layout

| Path | What it is |
|---|---|
| `radar/seeds.json` | Candidate products, each tied to a published trend report, plus control products for the audit |
| `radar/fill.py` | Fetches Google Trends series that are missing from the cache. Waits when Google refuses |
| `radar/radar.py` | Scores and ranks. `--rescore` works from the cache with no network |
| `radar/audit.py` | Tests the claim behind the weeks the radar leaves out |
| `radar/gtrends.py`, `radar/gsuggest.py` | Readers for Google Trends and Google/YouTube autocomplete (US) |
| `radar/cache/`, `radar/out/` | Cached answers and each edition's ranked output |
| `site/build.py` | Builds the whole site from the newest `radar/out/radar-*.json` and `site/content.json` |
| `site/content.json` | Hand-written notes per product: what it is, three checks before buying |
| `site/cards.py` | Draws the share images from the same radar file (needs headless Chrome and Pillow) |
| `site/social.py`, `social/` | The posting queue for an edition: text, link and card per post. Publishing needs the owner's approval |
| `site/assets/`, `site/og/` | Styles, the self-hosted font (SIL OFL), favicon, share images and the template of the default one |

## Build an edition

```
cd radar
python3 fill.py --max-age-hours 100     # refresh every series older than about four days
python3 radar.py --rescore              # writes out/radar-YYYY-MM-DD.json and .md
python3 audit.py                        # prints the left-out weeks test
cd ../site
python3 cards.py                        # share image per product page, plus 1080x1350 cards
python3 build.py --out ../dist          # writes ../dist/shoo-jowa-media/
python3 social.py                       # writes ../social/queue.json (posts are never sent from here)
```

Publish by copying `dist/shoo-jowa-media/*` over the `gh-pages` branch, committing and pushing. Then send
`urls.txt` to IndexNow with the key in `site/indexnow.key`.

## Score (0 to 100)

Rising against last year 35, in demand right now 20, steady demand 15, shopping intent 15, value per sale 10,
fresh trend report 5. Products with thin or coarse US data go to the watch list. The weeks in
`radar.LEFT_OUT` are excluded from every comparison; `audit.py` shows why.

## Rules that must hold

- Every Amazon link is a search link with `tag=teiglcc-20` and `rel="sponsored nofollow"`.
- No Amazon images, prices or ratings. The Associates disclosure appears on every page.
- No automation inside Amazon and no scraping of Amazon.
- Nothing here touches the BirdBit documentary channel.
- Report data that is missing as missing. Never fill a gap with a guess.
