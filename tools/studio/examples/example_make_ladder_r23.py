"""R23: the price elevator. Four laptop stills stand in one tall world, each at the height of its price (0.27 px a riyal), and the camera rides between them.
Two finished world pictures (screens off, screens on); each screen is faded up as the ride reaches it; motion blur is the ride's own speed. Usage: make_ladder.py cfg.json"""
import sys, json, subprocess, cv2, numpy as np, OpenEXR
sys.path.insert(0, "/home/claude/motion-v2/tools/studio/blendkit"); from duel_comp import tone
c = json.load(open(sys.argv[1])); BK = "/home/claude/hf/bk/r23"; ST = "/home/claude/reel1/r23/stock"
PR = [3299, 5999, 9499, 13999]; NM = ["neo", "air", "pro", "oled"]; K = 0.27; GLOW = [(255, 160, 120), (255, 214, 150), (165, 214, 255), (215, 135, 255)]       # BGR
W, H = 3600, 6400; CX, Y0 = W // 2, H - 1500                                                 # Y0 = height of the cheapest price in the world picture
wy = lambda p: Y0 - (p - PR[0]) * K
rd = lambda p: OpenEXR.File(p).channels()["RGBA"].pixels.astype(np.float32)


def world(on_m):
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]; xx = np.abs(np.linspace(-1, 1, W, dtype=np.float32))[None]
    g = np.clip(1 - xx * 1.5, 0, 1) ** 2 * (.55 + .45 * np.sin(yy * 9 + .6) ** 2); im = np.stack([14 + 34 * g, 9 + 17 * g, 10 + 22 * g], 2).astype(np.uint8)                 # a dark shaft with a soft light in the middle
    for q in range(0, 16000, 250):                                                              # the riyal ruler on both walls
        y = int(wy(q)); ln = 74 if q % 1000 == 0 else 34
        if 0 < y < H:
            for sx in (-1, 1): x0 = CX + sx * 536; cv2.line(im, (x0, y), (x0 - sx * ln, y), (150, 128, 140) if q % 1000 == 0 else (84, 70, 78), 3 if q % 1000 == 0 else 2, cv2.LINE_AA)
    for m, (p, n, gl) in enumerate(zip(PR, NM, GLOW)):
        on = m == on_m
        A, S = rd(f"{BK}/{n}_A.exr"), rd(f"{BK}/{n}_S.exr"); al = np.clip(A[..., 3:], 0, 1); lin = A[..., 2::-1] * .82 + (S[..., 2::-1] * 1.05 if on else 0); px = tone(lin) * 255
        s = .74; px = cv2.resize(px, None, fx=s, fy=s, interpolation=cv2.INTER_AREA); al = cv2.resize(al, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)[..., None]; h, w = al.shape[:2]
        rows = np.where(al[..., 0].max(1) > .5)[0]; base = int(wy(p)) + 330; y = base - rows.max(); x = CX - w // 2 + 6                                                        # the laptop's front edge stands on its shelf
        gy, gx = np.mgrid[0:420, 0:1300].astype(np.float32); lamp = np.exp(-((gx - 650) / 430) ** 2) * np.where(gy < 60, np.exp(-((gy - 60) / 26) ** 2), np.exp(-(gy - 60) / 95)) * (.62 if on else .22)
        reg = im[base - 60:base + 360, CX - 650:CX + 650].astype(np.float32); im[base - 60:base + 360, CX - 650:CX + 650] = np.clip(reg + lamp[..., None] * np.float32(gl) * .62, 0, 255).astype(np.uint8)
        bar = np.exp(-((np.arange(1000) - 500) / 330.) ** 4)[None, :, None]; im[base:base + 5, CX - 500:CX + 500] = np.clip(im[base:base + 5, CX - 500:CX + 500] * (1 - bar) + np.float32(gl) * bar * (1 if on else .45), 0, 255).astype(np.uint8)
        if on:                                                                                  # light of the screen on the shaft behind it
            hy, hx = np.mgrid[0:1000, 0:1500].astype(np.float32); ha = np.exp(-((hx - 750) / 330) ** 2 - ((hy - 430) / 195) ** 2) * .34; r = im[y - 120:y + 880, CX - 750:CX + 750].astype(np.float32); im[y - 120:y + 880, CX - 750:CX + 750] = np.clip(r + ha[..., None] * np.float32(gl), 0, 255).astype(np.uint8)
        reg = im[y:y + h, x:x + w].astype(np.float32); im[y:y + h, x:x + w] = np.clip(reg * (1 - al) + px, 0, 255).astype(np.uint8)
    return im


OFF = world(-1); half = lambda q: cv2.resize(q, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA); OFF2 = half(OFF); DIF = []
for m_ in range(4):                                                                              # what each screen adds to the dark world, as its own picture (rows y0..y1 only)
    y0 = int(wy(PR[m_])) - 1000; y0 -= y0 % 2; y1 = y0 + 2000; d_ = cv2.subtract(world(m_)[max(0, y0):y1], OFF[max(0, y0):y1]); DIF.append((max(0, y0), d_, half(d_)))
se = lambda x: x * x * x * (x * (6 * x - 15) + 10)


def price(t, keys):
    """keys = [(time, price), ...]: a smooth ride between the stops"""
    if t <= keys[0][0]: return float(keys[0][1])
    for (a, p), (b, q) in zip(keys, keys[1:]):
        if t <= b: return p + (q - p) * se((t - a) / max(b - a, 1e-6))
    return float(keys[-1][1])


def shoot(name, dur, keys, lit, zoom, off=None):
    """lit: per laptop, the time its screen comes on (or -1 = always on); zoom(t): 1 = ride, less = the whole ladder"""
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", "30", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", f"{ST}/{name}.mov"], stdin=subprocess.PIPE)
    n = round(dur * 30); out = []
    for i in range(n):
        t = i / 30; pr = price(t, keys); v = abs(price(t + 1 / 60, keys) - price(t - 1 / 60, keys)) * K * zoom(t); z = zoom(t); cyw = wy(pr) - 60
        if z < .999: mid = (wy(PR[0]) + wy(PR[3])) / 2 - 30; k = (1 - z) / (1 - c["zmin"]); cyw = cyw * (1 - k) + mid * k
        sm = z < .62; a, f, q, cy = (OFF2, z * 2, W / 4, cyw / 2) if sm else (OFF, z, W / 2, cyw); cv_ = 802 + 88 * (1 - z) / (1 - c["zmin"])
        fr = cv2.warpAffine(a, np.float32([[f, 0, 540 - f * q], [0, f, cv_ - f * cy]]), (1080, 1920), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        for m_, ((y0, d1, d2), tl) in enumerate(zip(DIF, lit)):
            g = 1.0 if tl < 0 else float(np.clip((t - tl) / .16, 0, 1)); g = g if tl < 0 or g in (0., 1.) else g * (.75 + .25 * np.sin(40 * t)); oy = y0 / 2 if sm else y0
            if off and off[m_] >= 0: g *= float(np.clip(1 - (t - off[m_]) / .22, 0, 1))                              # and goes dark once the lift has left it
            if g > 0 and cv_ + z * (y0 - cyw) < 1920 and cv_ + z * (y0 + 2000 - cyw) > 0:
                fr = cv2.addWeighted(fr, 1, cv2.warpAffine(d2 if sm else d1, np.float32([[f, 0, 540 - f * q], [0, f, cv_ - f * (cy - oy)]]), (1080, 1920), flags=cv2.INTER_LINEAR), g, 0)
        k = int(v * .55)
        if k >= 2: fr = cv2.blur(fr, (1, k | 1))
        p.stdin.write(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB).tobytes()); out.append([round(t, 3), round(pr, 1)])
    p.stdin.close(); p.wait(); return out


R = {}
if "up" in c: u = c["up"]; R["up"] = shoot("ladder_up", u["dur"], u["keys"], u["lit"], lambda t: 1.0 if t < u["zt"] else 1 - (1 - c["zmin"]) * se(min(1, (t - u["zt"]) / u["zd"])))
if "down" in c: u = c["down"]; R["down"] = shoot("ladder_down", u["dur"], u["keys"], [-1] * 4, lambda t: 1.0, u.get("off"))
json.dump(R, open("/home/claude/reel1/r23/ladder.json", "w")); 
