"""R21: the fold test. 33 true phases from open to shut (the way back is the same poses reversed: 64 phases a cycle, no in-betweens), then played with a speed that
runs away (0.9 -> 13 folds a second) with real shutter blur (12 sub-samples a frame), and lands open and still on the cut."""
import sys, json, glob, subprocess, cv2, numpy as np
sys.path.insert(0, "/home/claude/motion-v2/tools/studio/blendkit"); import interp
R = "/home/claude/reel1/r21"; BK = "/home/claude/hf/bk/r21_flap60"; DUR = float(sys.argv[1]); LAND = float(sys.argv[2])
fs = [cv2.imread(f) for f in sorted(glob.glob(f"{BK}/f_*.jpg"))]; n = len(fs)
h, w = fs[0].shape[:2]; gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
# the rim lamp's hard edge on the horizon is faded into a pool of light
ss = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
bg = fs[0].astype(np.float32); bg[int(h * .46):] = 0; cut = (1 - ss(400, 600, gy))[..., None]      # frame 0 has nothing in front of the glow
fs = [np.clip(f - np.minimum(f, bg) * cut, 0, 255).astype(np.uint8) for f in fs]
fs = [cv2.warpAffine(f, np.float32([[1, 0, 0], [0, 1, -94]]), (w, h), borderMode=cv2.BORDER_REFLECT) for f in fs]   # phone up, so the counter sits under it
K = 4; dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); half = []                 # small steps between true phases, used only inside the motion blur
for a, b in zip(fs[:32], fs[1:33]):
    ga, gb = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), cv2.cvtColor(b, cv2.COLOR_BGR2GRAY); fa, fb = dis.calc(ga, gb, None), dis.calc(gb, ga, None)
    half += [a] + [interp._mid(a, b, fa, fb, k / K, gx, gy) for k in range(1, K)]
half.append(fs[32]); PH = half + half[-2:0:-1]
N = len(PH); fps = 30; F = round(DUR * fps)
t = np.arange(0, DUR + .2, 1 / 960); v = np.where(t < LAND, .9 * (13 / .9) ** np.clip((t - .25) / (LAND - .75), 0, 1) ** 1.25, 0)
br = LAND - .32; v = np.where((t > br) & (t < LAND), v * np.clip(1 - (t - br) / .32, 0, 1) ** 1.3, v); ph = np.cumsum(v) / 960
tot = np.round(ph[-1]); ph *= tot / ph[-1]                              # lands exactly open
json.dump({"folds": [float(t[np.searchsorted(ph, k + .5)]) for k in range(int(tot))], "n": int(tot)}, open(f"{R}/flap.json", "w"))
p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", "30", "-i", "-", "-vf", "scale=1080:1920:flags=lanczos,unsharp=5:5:0.4:3:3:0.0", "-c:v", "libx264", "-crf", "12", "-preset", "medium", "-pix_fmt", "yuv420p", f"{R}/stock/flap3d.mov"], stdin=subprocess.PIPE)
for i in range(F):
    a_, b_ = (ph[min(int((i + q) / fps * 960), len(ph) - 1)] for q in (0, .6)); sp = (b_ - a_) * 64    # true phases crossed while the shutter is open
    if sp < 1.5: f = PH[int(round(((a_ + b_) / 2 % 1.0) * 64)) % 64 * K]                          # slow: one true, sharp frame
    else:
        S = min(24, max(8, int(sp * K) + 1)); acc = np.zeros((h, w, 3), np.uint16)
        for s in range(S): acc += PH[int(((a_ + (b_ - a_) * (s + .5) / S) % 1.0) * N) % N]
        f = (acc // S).astype(np.uint8)
    p.stdin.write(f.tobytes())
p.stdin.close(); p.wait(); print("folds", int(tot), "frames", F)
