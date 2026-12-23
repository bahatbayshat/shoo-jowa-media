"""R25: a 3D phone in real water. Real underwater plates (Adobe Stock) + the alpha frames of blendkit/sink.py + real bubbles filmed on black, laid over everything.
Clips: water_a (hook, the phone hangs in the light), dive (0 -> 6 m -> 1.5 m, with a depth ruler), dead (the screen flickers and goes out). Usage: make_water.py cfg.json"""
import sys, json, subprocess, cv2, numpy as np, OpenEXR
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, "/home/claude/motion-v2/tools/studio/blendkit"); from duel_comp import tone
C = json.load(open(sys.argv[1])); BK = "/home/claude/hf/bk/r25/f_"; ST = "/home/claude/reel1/r25/stock/"; PXM = 820                                   # film pixels a metre of water
rd = lambda n: OpenEXR.File(n).channels()["RGBA"].pixels.astype(np.float32)
PH = {}


def corners(i):
    """where the four corners of the glass fall in a 720 x 1040 frame at phase i (same pose and camera as blendkit/sink.py)"""
    a = 2 * np.pi * i / 90; rx, ry, rz = np.radians(-16 + 13 * np.sin(a)), np.radians(26 * np.sin(a + .9)), np.radians(9 + 9 * np.cos(a)); cx, sx, cy, sy, cz, sz = np.cos(rx), np.sin(rx), np.cos(ry), np.sin(ry), np.cos(rz), np.sin(rz)
    R = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]); f = 85 / 24 * 1040; P_ = []
    for x, y in ((-.39, .815), (.39, .815), (.39, -.815), (-.39, -.815)): X, Y, Z = R @ np.array([x, y, .044]); P_.append((360 + f * X / (8 - Z), 520 - f * Y / (8 - Z)))
    return np.float32(P_)


def phone(i):
    """true frames every third phase; the two between are the nearest true frame moved by the glass plane's exact homography (1.2 degrees at most)"""
    i %= 90
    if i not in PH:
        j = int(round(i / 3) * 3); A, S = rd(f"{BK}A{j % 90:03d}.exr"), rd(f"{BK}S{j % 90:03d}.exr"); al = np.clip(A[..., 3], 0, 1); a = tone(A[..., 2::-1] * 1.25); L = [np.clip(a * 255, 0, 255).astype(np.uint8), np.clip((tone(A[..., 2::-1] * 1.25 + S[..., 2::-1] * 1.15) - a) * 255, 0, 255).astype(np.uint8), (al * 255).astype(np.uint8)]
        if j != i: H_ = cv2.getPerspectiveTransform(corners(j), corners(i)); L = [cv2.warpPerspective(q, H_, (720, 1040), flags=cv2.INTER_CUBIC) for q in L]
        PH[i] = tuple(L)
    return PH[i]


class Plate:
    def __init__(s, f, ss, speed=1.0, vf="scale=1080:1920:flags=lanczos"):
        s.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(ss), "-i", ST + f, "-vf", f"setpts=PTS/{speed},fps=30,{vf}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE); s.last = None

    def read(s):
        b = s.p.stdout.read(1080 * 1920 * 3)
        if len(b) == 1080 * 1920 * 3: s.last = np.frombuffer(b, np.uint8).reshape(1920, 1080, 3)
        return s.last


def ruler():
    """a strip of 7.4 m of depth: ticks every 10 cm, numbers every metre"""
    h = int(7.6 * PXM); im = np.zeros((h, 150, 3), np.uint8); pil = Image.fromarray(im); d = ImageDraw.Draw(pil); f = ImageFont.truetype("/home/claude/hf/r24/assets/fonts/Rubik.ttf", 40); f.set_variation_by_axes([700])
    for k in range(76):
        y = int(k * PXM / 10); big, mid = k % 10 == 0, k % 5 == 0; d.line((0, y, 74 if big else 46 if mid else 26, y), fill=(235, 240, 240) if big else (140, 150, 150), width=5 if big else 3)
        if big and k: d.text((88, y - 26), str(k // 10), font=f, fill=(235, 240, 240))
    return np.array(pil)


RUL = ruler(); se = lambda x: x * x * x * (x * (6 * x - 15) + 10)
yy, xx = np.mgrid[0:1920, 0:1080].astype(np.float32); VG = np.clip(1.12 - .55 * (((xx - 540) / 760) ** 2 + ((yy - 900) / 1150) ** 2), .25, 1)[..., None]


def keyed(K, t):
    if t <= K[0][0]: return K[0][1]
    for (a, p), (b, q) in zip(K, K[1:]):
        if t <= b: return p + (q - p) * se((t - a) / max(b - a, 1e-6))
    return K[-1][1]


SOFT = np.array([v if v < 52 else 52 + (v - 52) * .20 for v in range(256)], np.uint8)                                       # the dead glass keeps only a trace of the lamp


def film(c):
    n = round(c["dur"] * 30); bg = Plate(c["bg"], c.get("bss", 0), c.get("bspeed", 1), c.get("bvf", "scale=1080:1920:flags=lanczos")); mc = Plate("macro.mov", c.get("mss", 0), c.get("mspeed", 1)); out = []
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", "30", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", f'{ST}{c["name"]}.mov'], stdin=subprocess.PIPE)
    lin = lambda K, t: float(np.interp(t, [q[0] for q in K], [q[1] for q in K]))
    for i in range(n):
        t = i / 30; dep = keyed(c["depth"], t); vel = (keyed(c["depth"], t + 1 / 60) - keyed(c["depth"], t - 1 / 60)) * 60 / 30 * PXM                      # pixels a frame
        im = bg.read(); q = int(np.clip(-vel * .16, -1e9, 1e9)); lum = np.exp(-.17 * dep) * c.get("lum", 1.0)
        shift = float(np.clip(dep * 60, 0, 380)); im = cv2.warpAffine(im, np.float32([[1.25, 0, -135], [0, 1.25, -60 - shift * .9]]), (1080, 1920), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        fr = im.astype(np.float32) * VG * np.float32([lum ** .55, lum ** .9, lum ** 1.5])                                                                 # red dies first, blue last
        if abs(vel) > 5: fr = cv2.blur(fr, (1, int(min(61, abs(vel) * .5)) | 1))
        k = c.get("scale", 1.0) * lin(c.get("z", [[0, 1], [99, 1]]), t); a, s, al = phone(i + c.get("ph0", 0)); a = cv2.LUT(a, SOFT) if c.get("soft") else a; h, w = al.shape; cx = 540 + 16 * np.sin(1.1 * t + .4); cy = c.get("cy", 800) + 22 * np.sin(1.35 * t) + np.clip(vel * .9, -90, 90) + lin(c.get("dy", [[0, 0], [99, 0]]), t)
        M = np.float32([[k, 0, cx - k * w / 2], [0, k, cy - k * h / 2]]); W_ = lambda q_: cv2.warpAffine(q_, M, (1080, 1920), flags=cv2.INTER_LINEAR); al_ = W_(al).astype(np.float32)[..., None] / 255; sg = lin(c["screen"], t)
        if c.get("flick"): sg *= 1.0 if (t < c["flick"][0] or t > c["flick"][1]) else (1.0 if np.sin(60 * t) + np.sin(37 * t) > -.2 else .12)
        glow = cv2.GaussianBlur(cv2.resize(W_(s), (135, 240)), (0, 0), 14); fr += cv2.resize(glow, (1080, 1920)).astype(np.float32) * .55 * sg                       # the screen lights the water round it
        px = W_(a).astype(np.float32) * np.float32([.95, .92, .78]) * (.35 + .65 * lum ** .6) + W_(s).astype(np.float32) * sg * np.float32([.97, .95, .90]); fr = fr * (1 - al_) + px
        b = mc.read(); b = cv2.warpAffine(b, np.float32([[1.15, 0, -80], [0, 1.15, -120 - q]]), (1080, 1920), borderMode=cv2.BORDER_REFLECT).astype(np.float32); b = np.clip(b - 58, 0, 255) * 1.35 * c.get("bub", .8) * (.35 + .65 * lum); b = b * np.float32([1.0, .93, .72])
        if abs(vel) > 6: b = cv2.blur(b, (1, int(min(71, abs(vel) * .8)) | 1))
        fr = 255 - (255 - np.clip(fr, 0, 255)) * (255 - np.clip(b, 0, 255)) / 255
        if c.get("ruler"):
            y0 = int(860 - dep * PXM); a0, a1 = max(0, y0), min(1920, y0 + RUL.shape[0]); st = RUL[a0 - y0:a1 - y0].astype(np.float32); fr[a0:a1, 0:150] = 255 - (255 - fr[a0:a1, 0:150]) * (255 - st * .85) / 255
            fr[857:863, 0:74] = fr[857:863, 0:74] * .1 + np.float32([255, 224, 95]) * .9
        p.stdin.write(cv2.cvtColor(np.clip(fr, 0, 255).astype(np.uint8), cv2.COLOR_BGR2RGB).tobytes()); out.append([round(t, 3), round(dep, 3)])
    p.stdin.close(); p.wait(); bg.p.kill(); mc.p.kill(); return out


json.dump({c["name"]: film(c) for c in C}, open("/home/claude/reel1/r25/water.json", "w"))
