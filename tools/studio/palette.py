"""JUWWA Studio palette engine (visual_system v4): no logo colours, a different look every reel.

- A curated library of accent palettes; the logo's neon lime (hue ~77 deg) and its neighbours are banned.
- pick(): scores each palette against the reel's own footage (colour harmony + caption contrast) and against the
  last reels' palettes (novelty), so two consecutive reels never share a look.
- restyle(): recolours an existing HyperFrames template that still carries the old lime tokens.

CLI
  python3 palette.py pick --reel R07 --clips a.mp4 b.mp4 [--apply index.html] [--json out.json]
  python3 palette.py restyle index.html --name ion-cyan
  python3 palette.py list
"""
import argparse, colorsys, json, os, subprocess, sys
import numpy as np

LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "radar_state", "palette_log.json")
LIME_HUE, LIME_BAN = 77.0, 45.0          # degrees: the whole yellow-green band around the logo lime is never used

# accent: highlight words, X-ray lines, lens rings, glow; soft: light tint of the accent; alert: "blocked / wrong" states
PALETTES = {
    "ion-cyan":      {"accent": "#19e3ff", "soft": "#c9f7ff", "alert": "#ff4d5e", "mood": "tech, precise, cool"},
    "solar-amber":   {"accent": "#ffb21e", "soft": "#ffe7b8", "alert": "#ff4d5e", "mood": "warm, energy, hardware"},
    "coral-signal":  {"accent": "#ff6b5a", "soft": "#ffd3cc", "alert": "#ffb21e", "mood": "human, urgent, bold"},
    "magenta-pulse": {"accent": "#ff3fa4", "soft": "#ffc9e6", "alert": "#ffb21e", "mood": "playful, pop, social"},
    "ultraviolet":   {"accent": "#a68bff", "soft": "#e3daff", "alert": "#ff4d5e", "mood": "AI, mystery, future"},
    "ice-blue":      {"accent": "#7cc4ff", "soft": "#dcefff", "alert": "#ff4d5e", "mood": "calm, clean, science"},
    "tangerine":     {"accent": "#ff8a1f", "soft": "#ffdcbc", "alert": "#ff4d5e", "mood": "fun, kinetic, retail"},
    "electric-blue": {"accent": "#4d8bff", "soft": "#d3e2ff", "alert": "#ff4d5e", "mood": "trust, enterprise, chips"},
    "rose-gold":     {"accent": "#ffad99", "soft": "#ffe6df", "alert": "#ff4d5e", "mood": "premium, design, lifestyle"},
    "white-steel":   {"accent": "#ffffff", "soft": "#d9e2ec", "alert": "#ff5a4f", "mood": "serious, news, minimal"},
}

OLD = {"hex": "#b6ff00", "rgb": "182,255,0", "soft": "#e6ffbd", "alert_hex": "#ff3b30", "alert_rgb": "255,59,48"}


def hx2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hue(h):
    r, g, b = (c / 255 for c in hx2rgb(h))
    hh, s, v = colorsys.rgb_to_hsv(r, g, b)
    return hh * 360, s, v


def lum(rgb):                                   # WCAG relative luminance
    def ch(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def hdist(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def footage_profile(clips, fps=1.0):
    """Saturation-weighted dominant hue, mean saturation and mean luminance of the reel's footage."""
    hs, ws, ls = [], [], []
    for c in clips:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", c, "-vf", f"fps={fps},scale=48:-2", "-f", "rawvideo",
                              "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        px = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.float32) / 255
        if not len(px):
            continue
        mx, mn = px.max(1), px.min(1)
        s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
        r, g, b = px.T
        hh = np.degrees(np.arctan2(np.sqrt(3) * (g - b), 2 * r - g - b)) % 360
        hs.append(hh); ws.append(s * mx); ls.append(0.2126 * r + 0.7152 * g + 0.0722 * b)
    if not hs:
        return {"hue": None, "sat": 0.0, "lum": 0.2}
    h, w, l = np.concatenate(hs), np.concatenate(ws), np.concatenate(ls)
    hist, edges = np.histogram(h, bins=36, range=(0, 360), weights=w)
    k = int(np.argmax(hist))
    return {"hue": float((edges[k] + edges[k + 1]) / 2), "sat": float(np.average(w) if w.sum() else 0), "lum": float(l.mean())}


def load_log():
    try:
        return json.load(open(LOG))
    except Exception:
        return []


def score(name, p, prof, recent):
    h, s, v = hue(p["accent"])
    if s > 0.2 and hdist(h, LIME_HUE) < LIME_BAN:
        return -1e9, "banned: logo lime"
    sc, why = 0.0, []
    cr = contrast(hx2rgb(p["accent"]), (10, 10, 12))   # highlight words sit on a dark caption scrim
    sc += min(cr, 12) / 12 * 2; why.append(f"contrast {cr:.1f}")
    if s <= 0.2:                                       # white/steel: no highlight colour, only for serious/news moods
        sc -= 2.5; why.append("achromatic")
    elif prof["hue"] is not None:
        d = hdist(h, prof["hue"])
        harm = 1.0 if d >= 120 else (0.6 if d >= 60 else 0.1)   # pop against the footage, never blend into it
        wgt = min(1.0, prof["sat"] / 0.15)                # muted footage: harmony matters less, colour pop matters more
        sc += harm * 3 * wgt + 1.5 * (1 - wgt); why.append(f"footage hue {prof['hue']:.0f} sat {prof['sat']:.2f} dist {d:.0f}")
    for i, r in enumerate(recent[:3]):                 # novelty: newest reel weighs most
        rp = PALETTES.get(r.get("palette"))
        if not rp:
            continue
        if r.get("palette") == name:
            sc -= 6 / (i + 1); why.append(f"used {i + 1} reel(s) ago")
        else:
            rh, rs, _ = hue(rp["accent"])
            if s > 0.2 and rs > 0.2 and hdist(h, rh) < 40:
                sc -= 2 / (i + 1); why.append(f"close to {r['palette']}")
    return sc, ", ".join(why)


def pick(reel, clips, mood=None, log=True):
    prof = footage_profile(clips)
    recent = [r for r in load_log() if r.get("reel") != reel][::-1]
    ranked = sorted(((score(n, p, prof, recent), n) for n, p in PALETTES.items()), reverse=True)
    if mood:
        ranked.sort(key=lambda t: (any(m.strip() in PALETTES[t[1]]["mood"] for m in mood.lower().split(",")), t[0][0]), reverse=True)
    (best, why), name = ranked[0]
    out = {"reel": reel, "palette": name, **PALETTES[name], "footage": prof, "why": why}
    if log:
        hist = [r for r in load_log() if r.get("reel") != reel] + [{"reel": reel, "palette": name}]
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        json.dump(hist[-30:], open(LOG, "w"), indent=1)
    return out


def restyle(html, name):
    p = PALETTES[name]
    a, s, al = p["accent"], p["soft"], p["alert"]
    ar, alr = ",".join(map(str, hx2rgb(a))), ",".join(map(str, hx2rgb(al)))
    for old, new in [(OLD["hex"], a), (OLD["hex"].upper(), a), (OLD["soft"], s), (OLD["soft"].upper(), s),
                     (f"rgba({OLD['rgb']},", f"rgba({ar},"), (OLD["alert_hex"], al), (f"rgba({OLD['alert_rgb']},", f"rgba({alr},")]:
        html = html.replace(old, new)
    left = [t for t in (OLD["hex"], OLD["rgb"]) if t in html.lower()]
    if left:
        raise ValueError(f"logo lime still present after restyle: {left}")
    return html


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("pick"); a.add_argument("--reel", required=True); a.add_argument("--clips", nargs="+", required=True)
    a.add_argument("--mood"); a.add_argument("--apply"); a.add_argument("--json"); a.add_argument("--no-log", action="store_true")
    b = sub.add_parser("restyle"); b.add_argument("html"); b.add_argument("--name", required=True)
    sub.add_parser("list")
    args = ap.parse_args()
    if args.cmd == "list":
        for n, p in PALETTES.items():
            h, s, v = hue(p["accent"])
            print(f"{n:14s} {p['accent']} hue {h:5.1f} contrast {contrast(hx2rgb(p['accent']), (10, 10, 12)):4.1f}  {p['mood']}")
    elif args.cmd == "restyle":
        open(args.html, "w").write(restyle(open(args.html).read(), args.name)); print("restyled", args.html, "->", args.name)
    else:
        out = pick(args.reel, args.clips, args.mood, log=not args.no_log)
        if args.apply:
            open(args.apply, "w").write(restyle(open(args.apply).read(), out["palette"]))
        if args.json:
            json.dump(out, open(args.json, "w"), indent=1)
        print(json.dumps(out, indent=1))
