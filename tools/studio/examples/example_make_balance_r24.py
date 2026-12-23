"""R24: the balance. Layers of blendkit/balance.py put together in 2D, exactly: the beam turns about its hub, each pan hangs from the beam's end and swings a little,
glowing points drop into the pans. Usage: make_balance.py cfg.json  (cfg: name, dur, tilt keys [[t, deg]...], points [[t, side, slot]...], glow keys)"""
import sys, json, subprocess, cv2, numpy as np, OpenEXR
sys.path.insert(0, "/home/claude/motion-v2/tools/studio/blendkit"); from duel_comp import tone
BK = "/home/claude/hf/bk/r24/"; ST = "/home/claude/reel1/r24/stock/"; g = json.load(open(BK + "geom.json")); PPU, V = g["ppu"], g["view"]; CE = np.cos(np.radians(g["el"]))
rd = lambda n: OpenEXR.File(BK + n + ".exr").channels()["RGBA"].pixels.astype(np.float32)
OUT = 150.0; K = OUT / PPU; HUB = (540.0, 684.0)                                                # pixels a unit in the film; where the hub stands


def lay(n, gain=1.0):
    A = rd(n + "_A"); return tone(A[..., 2::-1] * gain) * 255, np.clip(A[..., 3], 0, 1)


L = {n: lay(n, 1.15 if n[:3] == "pan" else 1.0) for n in ("stand", "beam", "panL", "panR")}
SCR = {}                                                                                        # what the phone's own light adds, as a picture to add
for n in ("panL", "panR"):
    A, S = rd(n + "_A"), rd(n + "_S"); SCR[n] = np.clip((tone(A[..., 2::-1] * 1.15 + S[..., 2::-1] * 1.25) - tone(A[..., 2::-1] * 1.15)) * 255, 0, 255)
ORB = {}
for n in ("orbC", "orbW"): A, S = rd(n + "_A"), rd(n + "_S"); ORB[n] = (tone(A[..., 2::-1] + S[..., 2::-1] * .9) * 255, np.clip(A[..., 3], 0, 1))
yy, xx = np.mgrid[0:1920, 0:1080].astype(np.float32)
BG = np.float32([15, 10, 9])[None, None] + np.exp(-((xx - 540) / 640) ** 2 - ((yy - 820) / 620) ** 2)[..., None] * np.float32([34, 22, 18]); BG[..., 0] += 10 * np.exp(-((xx - 180) / 380) ** 2 - ((yy - 900) / 420) ** 2); BG[..., 2] += 13 * np.exp(-((xx - 900) / 380) ** 2 - ((yy - 900) / 420) ** 2)
RND = np.random.default_rng(3).normal(0, 1.1, (1920, 1080, 1)).astype(np.float32); BG = BG + RND                                                                     # a little noise: no bands
HL = np.exp(-((xx - 270) / 230) ** 2 - ((yy - 960) / 230) ** 2)[..., None] * np.float32([255, 170, 70]) * .16; HR = np.exp(-((xx - 810) / 230) ** 2 - ((yy - 960) / 230) ** 2)[..., None] * np.float32([60, 95, 255]) * .16


def put(im, px, al, M, add=None, gain=1.0):
    """place one layer with a 2x3 matrix; add = its light, gain = how strong"""
    h, w = al.shape; c = M @ np.float32([[0, w, 0, w], [0, 0, h, h], [1, 1, 1, 1]]); x0, y0 = np.floor(c.min(1)).astype(int) - 2; x1, y1 = np.ceil(c.max(1)).astype(int) + 2
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(1080, x1), min(1920, y1)
    if x1 <= x0 or y1 <= y0: return
    N = M.copy(); N[0, 2] -= x0; N[1, 2] -= y0; sz = (x1 - x0, y1 - y0); a = cv2.warpAffine(al, N, sz, flags=cv2.INTER_AREA)[..., None]; p = cv2.warpAffine(px, N, sz, flags=cv2.INTER_AREA)
    if add is not None: p = p + gain * cv2.warpAffine(add, N, sz, flags=cv2.INTER_AREA)
    im[y0:y1, x0:x1] = im[y0:y1, x0:x1] * (1 - a) + p


def mtx(n, at, rot=0.0, k=None):
    """layer n: its own origin (the world point (0,0)) lands on `at`, turned by rot radians"""
    k = k or K; cx, cz, w, h = V[n]; ox, oy = (w / 2 - cx) * PPU, (h / 2 + cz * CE) * PPU; c, s = np.cos(rot) * k, np.sin(rot) * k
    return np.float32([[c, s, at[0] - c * ox - s * oy], [-s, c, at[1] + s * ox - c * oy]])


def half(a): return cv2.resize(a, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)


L0, SCR0, ORB0, P0 = dict(L), dict(SCR), dict(ORB), PPU                                         # the untouched layers, for close-ups
# mip: layers rendered larger than the film are brought down once, cleanly
if K < .75:
    f_ = OUT * 1.12 / PPU
    rs = lambda q: cv2.resize(q, None, fx=f_, fy=f_, interpolation=cv2.INTER_AREA)
    L = {n: (rs(p), rs(a)) for n, (p, a) in L.items()}; SCR = {n: rs(p) for n, p in SCR.items()}; ORB = {n: (rs(p), rs(a)) for n, (p, a) in ORB.items()}; PPU *= f_; K = OUT / PPU


def frame(tilt, swL=0.0, swR=0.0, gl=1.0, gr=1.0, pts=(), z=1.0, dx=0.0, dy=0.0, cam=None):
    """tilt in degrees, positive = the left pan is up; pts = [(side, x, y above the dish, brightness)]"""
    if cam:                                                                                    # a real close-up: every layer is placed at the larger scale, nothing is blown up afterwards
        global L, SCR, ORB, PPU, K, OUT, HUB
        cz, cx, cy = cam; keep = (L, SCR, ORB, PPU, K, OUT, HUB); L, SCR, ORB, PPU = (L0, SCR0, ORB0, P0) if cz > 1.12 else (L, SCR, ORB, PPU); OUT = keep[5] * cz; K = OUT / PPU
        HUB = (540.0, 880 + cz * (HUB[1] - cy)); base = cv2.warpAffine(BG + HL * gl + HR * gr, np.float32([[cz, 0, 540 - cz * cx], [0, cz, 880 - cz * cy]]), (1080, 1920), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        out = _draw(base, tilt, swL, swR, gl, gr, pts, 1.0, cz * (540 - cx), dy); L, SCR, ORB, PPU, K, OUT, HUB = keep; return out
    return _draw(BG + HL * gl + HR * gr, tilt, swL, swR, gl, gr, pts, z, dx, dy)


def _draw(im, tilt, swL, swR, gl, gr, pts, z, dx, dy):
    th = np.radians(tilt); hub = (540 + dx, HUB[1] + dy); arm = g["arm"] * OUT
    put(im, *L["stand"], mtx("stand", hub))
    for n, sd, sw, q in (("panL", -1, swL, gl), ("panR", 1, swR, gr)):
        at = (hub[0] + sd * arm * np.cos(th), hub[1] - (-sd) * arm * np.sin(th) * CE); put(im, *L[n], mtx(n, at, np.radians(sw)), SCR[n], q)
        for s_, px_, up, br in pts:
            if (s_ < 0) == (sd < 0):
                o = "orbC" if sd < 0 else "orbW"; c_ = (at[0] + px_ * OUT, at[1] + (g["drop"] - .10 - up) * OUT * CE + .55 * OUT * np.sin(np.radians(g["el"])) + 6)
                cv = np.float32([255, 170, 60]) if sd < 0 else np.float32([50, 95, 255]); y0, y1, x0, x1 = int(max(0, c_[1] - 120)), int(min(1920, c_[1] + 120)), int(max(0, c_[0] - 120)), int(min(1080, c_[0] + 120))
                if y1 > y0 and x1 > x0: im[y0:y1, x0:x1] += np.exp(-((xx[y0:y1, x0:x1] - c_[0]) ** 2 + (yy[y0:y1, x0:x1] - c_[1]) ** 2) / 46 ** 2)[..., None] * cv * .5 * br
                put(im, *ORB[o], mtx(o, c_))
    put(im, *L["beam"], mtx("beam", hub, -th))
    if z != 1.0: im = cv2.warpAffine(im, np.float32([[z, 0, 540 * (1 - z)], [0, z, 860 * (1 - z)]]), (1080, 1920), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return np.clip(im, 0, 255).astype(np.uint8)


def film(c):
    """a real little simulation: the beam is a damped spring that seeks a target tilt, the pans are pendulums shaken by it, points fall, bounce and knock the beam"""
    n = round(c["dur"] * 30); sub = 20; dt = 1 / 30 / sub; th, v, sw, sv = c.get("start", 0.0), c.get("vel", 0.0), 0.0, 0.0; tg = c["target"]; out = []
    kv = lambda K, t: float(np.interp(t, [q[0] for q in K], [q[1] for q in K]))
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", "30", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", f'{ST}{c["name"]}.mov'], stdin=subprocess.PIPE)
    W_, Z_ = c.get("w", 5.2), c.get("zeta", .20); hit = set()
    for i in range(n):
        t = i / 30; pts = []
        for j, (t0, side, x) in enumerate(c.get("pts", [])):
            u = t - t0
            if u < 0: continue
            fall = .24
            up = 1.9 * (1 - (u / fall) ** 2) if u < fall else (.16 * abs(np.sin(np.pi * (u - fall) / .17)) * (1 if u - fall < .17 else 0))
            if u >= fall and j not in hit: hit.add(j); v += side * c.get("kick", 34)                                 # a point on the left pushes the left pan down (tilt falls)
            pts.append((side, x, up, min(1, u / .08)))
        out.append((t, th)); z = 1 + c.get("push", .0) * (t / c["dur"])
        cam = None
        if c.get("cam"):
            C_ = c["cam"]; sm = lambda t: np.array([np.interp(t, [q[0] for q in C_], [q[k_] for q in C_]) for k_ in (1, 2, 3)])
            w_ = np.exp(-(np.linspace(-1, 1, 9) / .5) ** 2); cam = sum(sm(t + o_ * .13) * a_ for o_, a_ in zip(np.linspace(-1, 1, 9), w_)) / w_.sum(); spd = abs(sm(t + .02)[1] - sm(t - .02)[1]) / .04 * cam[0] / 30
            cam = None if cam[0] < 1.002 else tuple(cam)
        fr = frame(th, sw, sw, kv(c["gl"], t), kv(c["gr"], t), pts, z, cam=cam)
        if cam and spd * .5 > 3: fr = cv2.blur(fr, (int(spd * .5) | 1, 1))
        p.stdin.write(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB).tobytes())
        for _ in range(sub):
            tt = [q[1] for q in tg if q[0] <= t][-1]; acc = -W_ ** 2 * (th - tt) - 2 * Z_ * W_ * v; v += acc * dt; th += v * dt
            sa = -(7.5 ** 2) * sw - 1.6 * sv + .10 * acc; sv += sa * dt; sw += sv * dt
    p.stdin.close(); p.wait(); return [[round(a, 3), round(b, 2)] for a, b in out]


if __name__ == "__main__":
    if len(sys.argv) > 2: [cv2.imwrite(f"/tmp/bal_{i}.jpg", frame(*a[0], **a[1])) for i, a in enumerate(json.loads(sys.argv[2]))]
    else: json.dump({c["name"]: film(c) for c in json.load(open(sys.argv[1]))}, open("/home/claude/reel1/r24/balance.json", "w"))
