"""R20: licensed clip 619856060 (typing on a back-lit keyboard at night); the back-light dies in a wave, with one flicker (self-made grade).
And 477338744 (edit timeline): playback plays, then stutters and freezes on the word «لا»."""
import subprocess, cv2, numpy as np
R = "/home/claude/reel1/r20"; W, H = 1080, 1920
def reader(src, ss, dur, vf):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(ss), "-t", str(dur), "-i", src, "-vf", vf + ",fps=30", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    fr = []
    while True:
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3: break
        fr.append(np.frombuffer(b, np.uint8).reshape(H, W, 3))
    return fr
def writer(out):
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-", "-c:v", "libx264", "-crf", "12", "-preset", "veryfast", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
ease = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))

import sys
ONLY_EDIT = len(sys.argv) > 1 and sys.argv[1] == "e"
fr = [] if ONLY_EDIT else reader(f"{R}/stock/keys.mov", 5.2, 2.7, "crop=880:1564:200:356,scale=1080:1920:flags=lanczos"); w = writer("/tmp/none.mov" if ONLY_EDIT else f"{R}/stock/keys_off.mov")
X = np.linspace(0, 1, W, dtype=np.float32)[None]; Y = np.linspace(0, 1, H, dtype=np.float32)[:, None]
order = (0.35 * X + 0.65 * Y)                                    # the wave runs from the top row down to the near edge
T_OFF, SPAN = .46, .42
for i, f in enumerate(fr):
    t = i / 30
    a = ease((t - T_OFF - (order - .3) * SPAN) / .10)
    if T_OFF - .17 < t < T_OFF - .11: a = np.maximum(a, .75)      # one flicker before it dies
    x = f.astype(np.float32); r, g, b = x[..., 0], x[..., 1], x[..., 2]
    sm = cv2.resize(cv2.GaussianBlur(cv2.resize(x, (270, 480), interpolation=cv2.INTER_AREA), (0, 0), 4), (W, H)); skin = np.clip((sm[..., 0] - sm[..., 2] * 1.02 - 4) / 16, 0, 1); skin = cv2.GaussianBlur(skin, (0, 0), 5)
    reg = np.clip((Y - .36) / .10, 0, 1)                          # keyboard and deck, not the background
    k = (a * reg * (1 - skin))[..., None]
    lum = (.3 * r + .59 * g + .11 * b)[..., None]
    knee = 40.0; tgt = np.where(lum > knee, knee + (lum - knee) * .05, lum)   # glyphs and the glow between keys fall to the ambient level
    dark = x * (tgt / np.maximum(lum, 1)) * np.array([.78, .86, 1.0], np.float32)
    y = x * (1 - k) + dark * k
    y *= 1 - .22 * (a.mean() * (1 - k * .0))                      # the hands lose a little of the bounce light
    w.stdin.write(y.clip(0, 255).astype(np.uint8).tobytes())
w.stdin.close(); w.wait(); print("keys", len(fr))
import sys
if len(sys.argv) > 1 and sys.argv[1] == "k": sys.exit()

fr = reader(f"{R}/stock/edit.mov", .75, 2.4, "crop=1215:2160:1700:0,scale=1080:1920:flags=lanczos"); w = writer(f"{R}/stock/edit_lag.mov")
T_NO = 1.24; n = int(2.8 * 30); idx = []
for i in range(n):
    t = i / 30
    if t < T_NO: idx.append(min(int(i * 1.2), len(fr) - 1))
    else:
        base = int(T_NO * 30 * 1.2); u = t - T_NO
        idx.append(base + (0, 5, -3, 4, 0)[min(int(u / .1), 4)])  # stutters four times, then hangs
for i, j in enumerate(idx):
    f = fr[min(max(j, 0), len(fr) - 1)]; t = i / 30
    if t >= T_NO:
        u = t - T_NO; k = float(ease(u / .25)) * .45
        gray = cv2.cvtColor(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB); f = cv2.addWeighted(f, 1 - k, gray, k * .55, 0)
        if u < .42 and int(u / .1) % 2:                           # two torn bands during the stutter
            f = f.copy(); y0 = 620 + 260 * int(u / .2); f[y0:y0 + 90] = np.roll(f[y0:y0 + 90], 70, axis=1); f[y0 + 340:y0 + 380] = np.roll(f[y0 + 340:y0 + 380], -110, axis=1)
    w.stdin.write(f.astype(np.uint8).tobytes())
w.stdin.close(); w.wait(); print("edit", n)
