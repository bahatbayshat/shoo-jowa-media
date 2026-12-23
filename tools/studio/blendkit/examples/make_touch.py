"""R19: licensed clip 309947955 (a finger on a real touch screen, dark room), re-timed:
touch1 = a hover in slow motion, then six cuts, each one a real contact landing on its count (1..6);
touch2 = taps, then the finger comes down in slow motion and never lands (last line), while the screen dims."""
import json, subprocess, cv2, numpy as np, os
R = "/home/claude/reel1/r19"; W, H = 1080, 1920
w = json.load(open("/home/claude/voicelab/r19/out/words.json")); ws = lambda i: .25 + w[i]["s"]
C1, C2, C8, T = 2.37, 5.851, 23.33, 27.78
t6 = [ws(8) - .05 + i * .235 for i in range(6)]
CON = [3.84, 10.2, .60, 9.12, 11.24, 6.56]
print("t6", [round(x - C1, 2) for x in t6], "ws49", ws(49), "ws50", ws(50), "ws51", ws(51))


def seg(a, b, out_dur, name):
    """source seconds a..b stretched to out_dur, 30 fps, motion-interpolated when slowed; the wide band 2400x2160"""
    k = out_dur / (b - a); f = f"/tmp/r19seg_{name}.mov"
    mi = "minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1," if k > 1.1 else "fps=30,"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a:.3f}", "-t", f"{b - a + .16:.3f}", "-i", f"{R}/stock/touch.mov", "-vf",
                    f"crop=2400:2160:560:0,scale=1200:1080:flags=lanczos,setpts={k:.4f}*(PTS-STARTPTS),{mi}trim=duration={out_dur:.3f}", "-an", "-c:v", "libx264", "-crf", "8", "-preset", "veryfast", "-pix_fmt", "yuv420p", f], check=True)
    c = cv2.VideoCapture(f); fr = []
    while True:
        ok, x = c.read()
        if not ok: break
        fr.append(x)
    n = round(out_dur * 30)
    while len(fr) < n: fr.append(fr[-1])
    return fr[:n]


mask = np.ones((1080, 1), np.float32); mask[:260, 0] = np.linspace(0, 1, 260) ** 1.5; mask[-230:, 0] = np.linspace(1, 0, 230) ** 1.3
mask = (mask * 255).astype(np.uint8)
BG = np.zeros((H, W, 3), np.uint8); BG[:] = (9, 6, 10)


def lay(f, z=1.0, dim=1.0, y0=700):
    """the band sits in the lower part of a dark frame; z = zoom around the fingertip"""
    s = cv2.resize(f, None, fx=z, fy=z, interpolation=cv2.INTER_LINEAR) if z != 1 else f
    h, wd = s.shape[:2]; x = int((wd - W) * .5); y = int((h - 1080) * .75); s = s[y:y + 1080, x:x + W]
    out = BG.copy(); a = cv2.merge([cv2.resize(mask, (W, 1080))] * 3)
    roi = out[y0:y0 + 1080]; b = cv2.multiply(s, a, scale=1 / 255.) ; c = cv2.multiply(roi, 255 - a, scale=1 / 255.)
    x_ = cv2.add(b, c)
    out[y0:y0 + 1080] = x_
    return cv2.convertScaleAbs(out, alpha=dim) if dim < 1 else out


def write(frames, name):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", "30", "-i", "-", "-c:v", "libx264", "-crf", "11", "-preset", "veryfast", "-pix_fmt", "yuv420p", f"{R}/stock/{name}.mov"], stdin=subprocess.PIPE)
    for f in frames: p.stdin.write(f.tobytes())
    p.stdin.close(); p.wait(); print(name, len(frames) / 30)


pre = t6[0] - .10 - C1; out = []
fr = seg(7.62, 8.45, pre, "hover"); out += [lay(f, 1.0 + .10 * i / len(fr)) for i, f in enumerate(fr)]
for i, t in enumerate(CON):
    dur = .235 if i < 5 else C2 + .33 - (t6[5] - .10)
    s = seg(t - .10, t - .10 + dur, dur, f"c{i}"); z = (1.16, 1.02, 1.22, 1.06, 1.28, 1.10)[i]
    out += [lay(f, z + .04 * min(1, j / 6)) for j, f in enumerate(s)]
write(out, "touch1")
tips = []
for i in range(6):
    f = out[round((t6[i] - C1) * 30)].astype(np.int16); sk = (f[..., 2] > f[..., 0] + 34) & (f[..., 2] > 100); sk[:, :380] = 0
    sk = cv2.morphologyEx(sk.astype(np.uint8), cv2.MORPH_OPEN, np.ones((15, 15), np.uint8)); ys, xs = np.nonzero(sk); y1 = ys.max(); tips.append([int(np.median(xs[ys > y1 - 25])), int(y1)])
json.dump(tips, open(f"{R}/tips.json", "w")); print("tips", tips)
hold = ws(50) - .05 - C8; out = []
a = seg(8.0, 9.80, hold, "p2a"); out += [lay(f, 1.02 + .05 * i / len(a)) for i, f in enumerate(a)]
b = seg(9.80, 10.06, T + .2 - C8 - hold, "p2b"); n = len(b)
out += [lay(f, 1.07 + .10 * i / n, dim=1 - .62 * np.clip((i / n - .25) / .75, 0, 1)) for i, f in enumerate(b)]
write(out, "touch2")
