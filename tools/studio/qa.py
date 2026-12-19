"""Release gates for a finished reel. Exit code 1 if any gate fails.

  python3 qa.py reel.mp4 [--caption caption.txt] [--max-mb 19]
Gates: 1080x1920 at 30 fps; 3-90 s; -15..-13 LUFS and true peak <= -1 dBTP; no more than
3 flashes in any second (WCAG 2.3.1 photosensitivity); a visual change at least every 4 s (no static
stretch, short-form pacing research 2026); moov atom first (fast start); file small enough for the media host;
caption: no engagement asks, at most 5 hashtags (Instagram limit since Dec 2025), a keyword first line.
"""
import argparse, json, re, subprocess, sys
import cv2, numpy as np

ASK = re.compile(r"(?i)(أرسل|ارسل|شارك|تابع(?!ة)|علّق|علق|منشن|اكتب لنا|احفظ|لايك|share this|send (it|this) to|follow (us|for)|"
                 r"comment below|tag a friend|link in bio|#juwwa)")


def probe(path):
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                   "stream=codec_type,width,height,avg_frame_rate:format=duration,size",
                                   "-of", "json", path], capture_output=True, text=True).stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    n, d = map(int, v["avg_frame_rate"].split("/"))
    return {"w": v["width"], "h": v["height"], "fps": round(n / d, 2), "dur": float(j["format"]["duration"]),
            "mb": int(j["format"]["size"]) / 1e6, "audio": any(s["codec_type"] == "audio" for s in j["streams"])}


def loudness(path):
    err = subprocess.run(["ffmpeg", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    tail = err[err.rfind("Summary:"):]
    i = float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail).group(1))
    return i, tp


def frames(path):
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    g = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        g.append(cv2.cvtColor(cv2.resize(f, (90, 160)), cv2.COLOR_BGR2GRAY).astype(np.float32) / 255)
    return fps, g


def static_gap(fps, g, thr=0.05):
    """Longest stretch (s) without a visual change event. An event fires when the frame has drifted from the
    frame at the previous event by a mean absolute difference >= thr (cuts, camera moves, graphics, captions)."""
    if not g:
        return 0.0
    ref, last, worst = g[0], 0, 0
    for k in range(1, len(g)):
        if np.abs(g[k] - ref).mean() >= thr:
            worst = max(worst, k - last); ref, last = g[k], k
    worst = max(worst, len(g) - 1 - last)
    return worst / fps


def flashes(fps, g):
    """Max flashes in any 1 s window: a flash = a luma swing of 10%+ that reverses direction."""
    lum = np.array([x.mean() for x in g])
    d = np.diff(lum)
    big = np.where(np.abs(d) >= 0.10)[0]
    events, last = [], 0
    for k in big:
        s = np.sign(d[k])
        if last and s != last:
            events.append(k / fps)
        last = s
    worst = max((sum(1 for e in events if t <= e < t + 1) for t in np.arange(0, len(lum) / fps, 0.25)), default=0)
    return worst // 2 + (worst % 2)   # two reversals make one flash


def faststart(path):
    head = open(path, "rb").read(1 << 16)
    m, d = head.find(b"moov"), head.find(b"mdat")
    return m != -1 and (d == -1 or m < d)


def run(path, caption=None, max_mb=19.0):
    p, (i, tp) = probe(path), loudness(path)
    fps, g = frames(path)
    gap = static_gap(fps, g)
    res = {
        "format_1080x1920_30fps": p["w"] == 1080 and p["h"] == 1920 and abs(p["fps"] - 30) < 0.1,
        "duration_3_90s": 3 <= p["dur"] <= 90,
        "audio_present": p["audio"],
        "loudness_-15_-13_LUFS": -15 <= i <= -13,
        "true_peak_<=-1": tp <= -1.0,
        "flashes_<=3_per_s": flashes(fps, g) <= 3,
        "visual_change_every_<=4s": gap <= 4.0,
        "faststart": faststart(path),
        f"size_<={max_mb}MB": p["mb"] <= max_mb,
    }
    if caption:
        cap = open(caption, encoding="utf-8").read()
        first = cap.strip().splitlines()[0] if cap.strip() else ""
        res["caption_no_engagement_ask"] = not ASK.search(cap)
        res["caption_hashtags_<=5"] = len(re.findall(r"(?<!\w)#\w+", cap)) <= 5
        res["caption_keyword_first_line"] = 0 < len(first) <= 150 and not first.startswith("#")
    return {"file": path, "measured": {**p, "lufs": i, "true_peak": tp, "longest_static_s": round(gap, 2)},
            "gates": res, "pass": all(res.values())}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("video"); ap.add_argument("--caption"); ap.add_argument("--max-mb", type=float, default=19.0)
    a = ap.parse_args()
    r = run(a.video, a.caption, a.max_mb)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    sys.exit(0 if r["pass"] else 1)
