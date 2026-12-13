"""screenkit — tracked screen replacement for green-screen phone footage (R17, 13 Dec 2026).

Per frame: key the green screen, find its four corners (convex hull -> 4-point polygon, minAreaRect fallback), smooth the
corners over time, warp a UI image drawn in screen space onto them, composite it under everything that is not green
(fingers, notch, punch hole stay real), despill the rim, then an optional post step (e.g. a loupe). Two decode passes
(corners first, then render), so nothing is held in memory.

    import screenkit as sk
    sk.render(src, ss, dur, out_mp4, ui_fn, canvas=(900, 2012), slow=1.0, post_fn=None)
    ui_fn(t, quad) -> HxWx3 uint8 image in screen space (canvas size); t = seconds from the clip's start
    post_fn(frame, t, quad, Hm) -> frame (RGB uint8, 1080x1920); Hm maps screen space -> frame
    sk.layer(html_body, size, path)  -> renders an HTML layer with headless Chrome (IBM Plex Sans Arabic available)
    sk.loupe(frame, center_xy, src_xy, r=190, zoom=3.0, k=1.0, ring=(255,255,255))
"""
import os, subprocess, json
import numpy as np
import cv2

W, H, FPS = 1080, 1920, 30
FONT_DIR = "/home/claude/shoo-jowa-media/tools/studio/assets/fonts"


def _frames(src, ss, dur, slow=1.0):
    vf = f"setpts={slow}*PTS,fps={FPS},scale={W}:{H}:flags=lanczos"
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{ss}", "-t", f"{dur / slow + 0.2:.3f}", "-i", src, "-an", "-vf", vf,
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    n = int(round(dur * FPS))
    for i in range(n):
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3:
            break
        yield i, np.frombuffer(b, np.uint8).reshape(H, W, 3)
    p.stdout.close(); p.wait()


def _greenness(im):
    im = im.astype(np.int16)
    return im[..., 1] - np.maximum(im[..., 0], im[..., 2])


def _order(pts):
    c = pts.mean(0)
    a = np.arctan2(pts[:, 1] - c[1], pts[:, 0] - c[0])
    p = pts[np.argsort(a)]                       # clockwise from about -180 deg (left)
    s = p.sum(1); tl = int(np.argmin(s))
    return np.roll(p, -tl, axis=0)               # TL, TR, BR, BL


def _quad(g, thr):
    m = (g > thr).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cs:
        return None, 0
    c = max(cs, key=cv2.contourArea); area = cv2.contourArea(c)
    hull = cv2.convexHull(c); peri = cv2.arcLength(hull, True)
    for eps in (0.02, 0.03, 0.015, 0.045):
        ap = cv2.approxPolyDP(hull, eps * peri, True)
        if len(ap) == 4:
            return _order(ap.reshape(4, 2).astype(np.float32)), area
    return _order(cv2.boxPoints(cv2.minAreaRect(c)).astype(np.float32)), area


def track(src, ss, dur, slow=1.0, win=5):
    """Corners for every output frame (smoothed) and the key thresholds measured from the clip."""
    Q, A, meds = [], [], []
    for i, f in _frames(src, ss, dur, slow):
        g = _greenness(f)
        if i == 0:
            m0 = g > 50
            d = float(np.median(g[m0])) if m0.any() else 120.0
            lo, hi, thr = 0.18 * d, 0.50 * d, 0.45 * d
        q, a = _quad(g, thr)
        Q.append(q); A.append(a)
    med = np.median([a for a in A if a]) if any(A) else 0
    last = None
    for i in range(len(Q)):                      # drop frames where a hand hides most of the screen: keep the last good quad
        if Q[i] is None or A[i] < 0.6 * med:
            Q[i] = last
        last = Q[i] if Q[i] is not None else last
    first = next(q for q in Q if q is not None)
    Q = np.array([q if q is not None else first for q in Q])
    k = win // 2
    P = np.pad(Q, ((k, k), (0, 0), (0, 0)), mode="edge")
    S = np.stack([P[i:i + len(Q)] for i in range(win)]).mean(0)
    return S, (lo, hi)


def render(src, ss, dur, out, ui_fn, canvas=(900, 2012), slow=1.0, post_fn=None, crf=16):
    Q, (lo, hi) = track(src, ss, dur, slow)
    cw, ch = canvas
    srcq = np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]])
    tmp = out[:-4] + ".tmp.mp4"
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", f"{FPS}",
                            "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", f"{crf}", "-pix_fmt", "yuv420p", tmp],
                           stdin=subprocess.PIPE)
    for i, f in _frames(src, ss, dur, slow):
        t = i / FPS
        q = Q[min(i, len(Q) - 1)]
        # the green area runs a little past the visible glass edge: push the UI 0.6% outward so no green rim shows
        c = q.mean(0); qq = (c + (q - c) * 1.03).astype(np.float32)
        Hm = cv2.getPerspectiveTransform(srcq, qq)
        ui = ui_fn(t, q)
        warped = cv2.warpPerspective(ui, Hm, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        g = _greenness(f).astype(np.float32)
        # key only inside the tracked screen (grown 4%): green things in the background stay as they are
        zone = np.zeros((H, W), np.uint8)
        cv2.fillConvexPoly(zone, (c + (q - c) * 1.06).astype(np.int32), 1, cv2.LINE_AA)
        zone = cv2.dilate(zone, np.ones((25, 25), np.uint8)).astype(np.float32)
        a = np.clip((g - lo) / max(hi - lo, 1.0), 0, 1) * zone
        a = cv2.GaussianBlur(a, (3, 3), 0)[..., None]
        fr = f.astype(np.float32)
        # despill inside the screen zone (rim, fingers and thumbs over the glass): green no higher than red/blue
        spill = (zone > 0) & (a[..., 0] < 0.98)
        mx = np.maximum(fr[..., 0], fr[..., 2])
        fr[..., 1] = np.where(spill, np.minimum(fr[..., 1], mx + 6), fr[..., 1])
        comp = (fr * (1 - a) + warped.astype(np.float32) * a).astype(np.uint8)
        if post_fn is not None:
            comp = post_fn(comp, t, q, Hm)
        enc.stdin.write(np.ascontiguousarray(comp).tobytes())
    enc.stdin.close(); enc.wait()
    if enc.returncode == 0:
        os.replace(tmp, out)
    return Q


def zoom(frame, cx, cy, z):
    """Crop-zoom a frame by z around (cx, cy), clamped to the frame (a push-in that reframes a small subject)."""
    w, h = W / z, H / z
    x0 = min(max(cx - w / 2, 0), W - w); y0 = min(max(cy - h / 2, 0), H - h)
    M = np.float32([[z, 0, -x0 * z], [0, z, -y0 * z]])
    return cv2.warpAffine(frame, M, (W, H), flags=cv2.INTER_CUBIC)


def to_frame(Hm, x, y):
    p = Hm @ np.array([x, y, 1.0]); return float(p[0] / p[2]), float(p[1] / p[2])


def loupe(frame, center, src, r=190, zoom=3.0, k=1.0, ring=(255, 255, 255), line=True):
    """A round magnifier: the area around `src` (frame px) magnified `zoom` times, drawn as a circle of radius r*k at
    `center`, with a ring and a thin line back to the source point. k in 0..1 animates it in."""
    if k <= 0.01:
        return frame
    R = max(int(r * k), 2)
    sx, sy = src; s = r / zoom
    x0, y0 = int(sx - s), int(sy - s)
    x0 = min(max(x0, 0), W - int(2 * s) - 1); y0 = min(max(y0, 0), H - int(2 * s) - 1)
    crop = frame[y0:y0 + int(2 * s), x0:x0 + int(2 * s)]
    mag = cv2.resize(crop, (2 * R, 2 * R), interpolation=cv2.INTER_CUBIC)
    cx, cy = int(center[0]), int(center[1])
    out = frame.copy()
    if line:
        cv2.line(out, (int(sx), int(sy)), (cx, cy), ring, 3, cv2.LINE_AA)
        cv2.circle(out, (int(sx), int(sy)), 26, ring, 3, cv2.LINE_AA)
    # soft shadow
    sh = np.zeros((H, W), np.float32); cv2.circle(sh, (cx + 8, cy + 14), R + 6, 1.0, -1, cv2.LINE_AA)
    sh = cv2.GaussianBlur(sh, (0, 0), 14)[..., None] * 0.45
    out = (out.astype(np.float32) * (1 - sh)).astype(np.uint8)
    m = np.zeros((2 * R, 2 * R), np.uint8); cv2.circle(m, (R, R), R - 1, 255, -1, cv2.LINE_AA)
    ya, yb, xa, xb = cy - R, cy + R, cx - R, cx + R
    if ya < 0 or xa < 0 or yb > H or xb > W:
        return out
    roi = out[ya:yb, xa:xb].astype(np.float32); mm = (m.astype(np.float32) / 255)[..., None]
    out[ya:yb, xa:xb] = (roi * (1 - mm) + mag.astype(np.float32) * mm).astype(np.uint8)
    cv2.circle(out, (cx, cy), R, ring, 7, cv2.LINE_AA)
    return out


def layer(body_html, size, path, bg="transparent"):
    """Render an HTML fragment (screen-space UI) to a PNG with headless Chrome. Fonts: 'Plex' (IBM Plex Sans Arabic)."""
    w, h = size
    fonts = "".join(f"@font-face{{font-family:Plex;src:url(file://{FONT_DIR}/{f});font-weight:{wt}}}"
                    for f, wt in (("IBMPlexSansArabic-Regular.ttf", 400), ("IBMPlexSansArabic-SemiBold.ttf", 600),
                                  ("IBMPlexSansArabic-Bold.ttf", 700)))
    doc = (f"<!doctype html><html><head><meta charset='utf-8'><style>{fonts}html,body{{margin:0;width:{w}px;height:{h}px;"
           f"background:{bg};overflow:hidden;font-family:Plex,sans-serif}}</style></head><body>{body_html}</body></html>")
    hp = path[:-4] + ".html"; open(hp, "w").write(doc)
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    f"--window-size={w},{h}", "--default-background-color=00000000", f"--screenshot={path}", f"file://{hp}"],
                   check=True, capture_output=True)
    return path


def rgba(path):
    im = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if im.shape[2] == 3:
        im = np.dstack([im, np.full(im.shape[:2], 255, np.uint8)])
    return cv2.cvtColor(im, cv2.COLOR_BGRA2RGBA)


def over(base, top_rgba, dx=0, dy=0, alpha=1.0):
    """Paste an RGBA layer onto an RGB base at an offset, with an extra opacity."""
    if alpha <= 0:
        return base
    h, w = top_rgba.shape[:2]; Hb, Wb = base.shape[:2]
    x0, y0 = max(dx, 0), max(dy, 0); x1, y1 = min(dx + w, Wb), min(dy + h, Hb)
    if x1 <= x0 or y1 <= y0:
        return base
    t = top_rgba[y0 - dy:y1 - dy, x0 - dx:x1 - dx].astype(np.float32)
    a = t[..., 3:4] / 255.0 * alpha
    out = base.copy()
    out[y0:y1, x0:x1] = (base[y0:y1, x0:x1].astype(np.float32) * (1 - a) + t[..., :3] * a).astype(np.uint8)
    return out


def ease(x):
    x = min(max(x, 0.0), 1.0); return 1 - (1 - x) ** 3


def back(x, s=1.70158):
    x = min(max(x, 0.0), 1.0); x -= 1; return x * x * ((s + 1) * x + s) + 1
