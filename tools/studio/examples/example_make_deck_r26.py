"""R26: (1) hook and closing shot: laptop stills on a lit floor, thrown off and brought in like cards; (2) a deck of three footage cards that are swiped away, yes to the right, no to the left.
The text rides on the cards in HTML with the same curve (power2.in = u^3, turning round x 540, y 900). Usage: make_deck.py cfg.json"""
import sys, json, subprocess, cv2, numpy as np, OpenEXR
sys.path.insert(0, "/home/claude/motion-v2/tools/studio/blendkit"); from duel_comp import tone
C = json.load(open(sys.argv[1])); ST = "/home/claude/reel1/r26/stock/"; rd = lambda n: OpenEXR.File(n).channels()["RGBA"].pixels.astype(np.float32)
yy, xx = np.mgrid[0:1920, 0:1080].astype(np.float32); se = lambda x: x * x * x * (x * (6 * x - 15) + 10); eo = lambda x: 1 - (1 - x) ** 3
W, H, R, CX, CY = 924, 1560, 58, 540, 900; TS = .34


def writer(name): return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", "30", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", f"{ST}{name}.mov"], stdin=subprocess.PIPE)


def put(p, fr): p.stdin.write(cv2.cvtColor(np.clip(fr, 0, 255).astype(np.uint8), cv2.COLOR_BGR2RGB).tobytes())


# ------------------------------------------------------------------ laptops
LAP = {}


def lap(n, A, S):
    a, s = rd(A), rd(S); al = np.clip(a[..., 3], 0, 1); b = tone(a[..., 2::-1] * 1.05) * 255; g = np.clip(tone(a[..., 2::-1] * 1.05 + s[..., 2::-1] * 1.1) * 255 - b, 0, 255); r, c = np.where(al.max(1) > .4)[0], np.where(al.max(0) > .4)[0]; sl = np.s_[max(0, r[0] - 4):r[-1] + 5, max(0, c[0] - 4):c[-1] + 5]
    LAP[n] = (b[sl], g[sl], al[sl])


def stage(col): g = np.exp(-((xx - 540) / 560) ** 2 - ((yy - 820) / 470) ** 2)[..., None]; f = np.exp(-((xx - 540) / 520) ** 4 - ((yy - 1090) / 26) ** 2)[..., None]; return np.float32([15, 10, 10]) + g * np.float32(col) * .16 + f * np.float32(col) * .22


def draw(fr, n, x, y, k, rot, on):
    b, g, al = LAP[n]; h, w = al.shape; c, s = np.cos(rot) * k, np.sin(rot) * k; M = np.float32([[c, s, x - c * w / 2 - s * h / 2], [-s, c, y + s * w / 2 - c * h / 2]]); T = lambda q: cv2.warpAffine(q, M, (1080, 1920), flags=cv2.INTER_AREA)
    a = T(al)[..., None]; p = T(b) + on * T(g); q = cv2.GaussianBlur(cv2.resize(T(g), (135, 240)), (0, 0), 15); fr = fr + cv2.resize(q, (1080, 1920)) * .30 * on; return fr * (1 - a) + p


BL = None


def bills(i, k, cx, cy, blur=0):
    """one frame of the green-screen bank-note burst, keyed and despilled, scaled by k about its own centre (540, 960)"""
    global BL
    if BL is None: q = subprocess.run(["ffmpeg", "-v", "error", "-i", ST + "bills.mov", "-vf", "fps=30", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE).stdout; BL = np.frombuffer(q, np.uint8).reshape(-1, 1920, 1080, 3)
    if i < 0 or i >= len(BL): return None
    im = cv2.warpAffine(BL[i], np.float32([[k, 0, cx - 540 * k], [0, k, cy - 960 * k]]), (1080, 1920), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=(4, 254, 66)).astype(np.float32); g = im[..., 1] - np.maximum(im[..., 0], im[..., 2]); a = np.clip(1.12 - g / 95, 0, 1); im[..., 1] = np.minimum(im[..., 1], np.maximum(im[..., 0], im[..., 2]) + 6)
    if blur: a = cv2.GaussianBlur(a, (0, 0), blur); im = cv2.GaussianBlur(im, (0, 0), blur)
    return im, a[..., None]


def laptops(c):
    p = writer(c["name"]); n = round(c["dur"] * 30); tb = c.get("bills")
    for i in range(n):
        t = i / 30; B = np.zeros((1920, 1080, 3), np.float32); mix = 0.0 if c.get("t") is None else float(np.clip((t - c["t"]) / .4, 0, 1)); fr = stage(c["colA"]) * (1 - mix) + stage(c.get("colB", c["colA"])) * mix; bob = 7 * np.sin(1.5 * t); z = c["z"][0] + (c["z"][1] - c["z"][0]) * t / c["dur"]
        if c.get("rain") and t < tb + .3:                                                         # a thin fall of notes from the first frame
            for k_, y_, i_ in ((1.7, 640, 34), (2.4, 560, 52)):
                q = bills(int(t * 30) + i_, k_, 540, y_)
                if q: w_ = float(np.clip((tb + .3 - t) / .3, 0, 1)); fr = fr * (1 - q[1] * w_) + q[0] * .72 * q[1] * w_
        if tb is not None and t >= tb:
            q = bills(int((t - tb) * 30) + 8, 1.55, 540, 1010)
            if q: fr = fr * (1 - q[1]) + q[0] * np.float32([.92, 1.0, .96]) * .92 * q[1]
        if c.get("t") is None: fr = draw(fr, c["a"], 540, 820 + bob, z, 0, 1)
        else:
            u = np.clip((t - c["t"]) / TS, 0, 1) ** 3; v = eo(np.clip((t - c["t"] - .12) / .42, 0, 1))
            if u < 1: fr = draw(fr, c["a"], 540 - 1300 * u, 820 + bob - 60 * u, z, .28 * u, 1)
            if t > c["t"] + .12: fr = draw(fr, c["b"], 540 + 1250 * (1 - v), 820 + bob, z, -.10 * (1 - v), float(np.clip((t - c["t"] - .42) / .14, 0, 1)))
            sp = abs(np.clip((t + .017 - c["t"]) / TS, 0, 1) ** 3 - np.clip((t - .017 - c["t"]) / TS, 0, 1) ** 3) * 1300
            if sp > 14: fr = cv2.blur(np.clip(fr, 0, 255).astype(np.uint8), (int(min(61, sp * .35)) | 1, 1)).astype(np.float32)
        if tb is not None and t >= tb:
            q = bills(int((t - tb) * 30) + 22, 3.3, 540, 1250, 3.0)
            if q: fr = fr * (1 - q[1] * .92) + q[0] * .62 * q[1] * .92
        put(p, fr)
    p.stdin.close(); p.wait()


# ------------------------------------------------------------------ cards
class Clip:
    def __init__(s, f, ss, lift=1.0): s.lut = None if lift == 1 else np.clip(255 * (np.arange(256) / 255) ** lift * 1.08, 0, 255).astype(np.uint8); s.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(ss), "-i", ST + f, "-vf", "fps=30,scale=1080:1920:flags=lanczos", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE); s.last = None

    def read(s):
        b = s.p.stdout.read(1080 * 1920 * 3)
        if len(b) == 1080 * 1920 * 3: s.last = np.frombuffer(b, np.uint8).reshape(1920, 1080, 3) if s.lut is None else cv2.LUT(np.frombuffer(b, np.uint8).reshape(1920, 1080, 3), s.lut)
        return s.last


MASK = np.zeros((1920, 1080), np.uint8); x0, y0 = CX - W // 2, CY - H // 2
cv2.rectangle(MASK, (x0 + R, y0), (x0 + W - R, y0 + H), 255, -1); cv2.rectangle(MASK, (x0, y0 + R), (x0 + W, y0 + H - R), 255, -1)
for a, b in ((x0 + R, y0 + R), (x0 + W - R, y0 + R), (x0 + R, y0 + H - R), (x0 + W - R, y0 + H - R)): cv2.circle(MASK, (a, b), R, 255, -1, cv2.LINE_AA)
MASK = cv2.GaussianBlur(MASK, (3, 3), 0); EDGE = cv2.subtract(MASK, cv2.erode(MASK, np.ones((9, 9), np.uint8)))
SH = cv2.LUT(MASK, np.arange(256, dtype=np.uint8)); SH = cv2.resize(cv2.GaussianBlur(cv2.resize(SH, (270, 480)), (0, 0), 12), (1080, 1920))
GR = np.clip(1 - .60 * np.clip((yy - 960) / 240, 0, 1) - .38 * np.clip((520 - yy) / 300, 0, 1), .3, 1)[..., None]                                       # the card is darker where words stand


def card(fr, im, k, x, y, rot, dim, edge):
    c, s = np.cos(rot) * k, np.sin(rot) * k; M = np.float32([[c, s, CX + x - c * CX - s * CY], [-s, c, CY + y + s * CX - c * CY]]); T = lambda q, f=cv2.INTER_LINEAR: cv2.warpAffine(q, M, (1080, 1920), flags=f)
    z = 1.0; pic = im.astype(np.float32) * GR * dim; sh = T(SH).astype(np.float32)[..., None] / 255; fr = fr * (1 - .55 * sh); a = T(MASK).astype(np.float32)[..., None] / 255; e = T(EDGE).astype(np.float32)[..., None] / 255
    return fr * (1 - a) + T(pic) * a + e * np.float32(edge) * .85


def deck(c):
    p = writer(c["name"]); n = round(c["dur"] * 30); K = c["cards"]; clips = [Clip(k["f"], k["ss"], k.get("lift", 1.0)) for k in K]; cur = [None] * len(K)
    for i in range(n):
        t = i / 30; j = sum(t >= k["t"] + TS for k in K[:-1]); j = min(j, len(K) - 1); act = range(j, min(j + 2, len(K)))
        for q in act: cur[q] = clips[q].read() if (q == j or t >= K[j]["t"] - .05) else (cur[q] if cur[q] is not None else clips[q].read())
        u = np.clip((t - K[j]["t"]) / TS, 0, 1); w = se(np.clip((t - K[j]["t"] - .06) / (TS - .06), 0, 1)); im = cur[j]; z = 1.04 + .05 * (t - (K[j - 1]["t"] if j else 0)) / 4
        base = cv2.resize(cv2.GaussianBlur(cv2.resize(im, (108, 192)), (0, 0), 9), (1080, 1920)).astype(np.float32); nx = cur[j + 1] if j + 1 < len(K) else None
        if nx is not None: base = base * (1 - w) + cv2.resize(cv2.GaussianBlur(cv2.resize(nx, (108, 192)), (0, 0), 9), (1080, 1920)).astype(np.float32) * w
        fr = base * .36 + np.float32([12, 9, 9]); en = 1.0 if j or c.get("enter") is None else eo(np.clip(t / c["enter"], 0, 1))
        if nx is not None: fr = card(fr, nx, .93 + .07 * w, 0, 44 * (1 - w), 0, .42 + .58 * w, (150, 150, 160))
        d = K[j]["dir"]; u3 = u ** 3; zz = cv2.warpAffine(im, np.float32([[z, 0, 540 * (1 - z)], [0, z, 820 * (1 - z)]]), (1080, 1920), flags=cv2.INTER_LINEAR)
        fr = card(fr, zz, 1.0, d * 1350 * u3, -60 * u3 + 900 * (1 - en) ** 2, -d * .28 * u3, 1.0, K[j]["edge"] if t > K[j].get("te", 99) else (170, 170, 180)); put(p, fr)
    p.stdin.close(); p.wait(); [k.p.kill() for k in clips]


for c in C["laps"]: lap(*c)
for c in C["shots"]: (laptops if c["kind"] == "lap" else deck)(c)
